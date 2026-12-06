"""Foundation CLI. Unavailable product commands fail explicitly, never simulate."""

import argparse
import json
import platform
import sys
from contextlib import suppress
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import time
from typing import Any

from aurum import __version__
from aurum.backtest import run_backtest
from aurum.backtest_input import load_replay, verify_oos_replay
from aurum.benchmark import run_benchmark
from aurum.bridge import (
    BAR_SECONDS,
    BridgeContext,
    encode_signal,
    publication,
    replace_signal,
    signal_filename,
)
from aurum.config import Settings, load_config
from aurum.data_quality import TIMEFRAME_SECONDS
from aurum.journal import record_bridge
from aurum.model_quality import CLASSES
from aurum.model_registry import digest, feature_hash, publish_model, training_config_hash
from aurum.mt5_client import bridge_session, diagnose, fetch_history
from aurum.predict import predict_latest
from aurum.research_input import load_inference_history, load_research_input
from aurum.tester_replay import encode_replay
from aurum.train import evaluate_history

RESEARCH = ("train", "evaluate")
REGISTRY = Path("models")


def _register(
    report: dict[str, Any],
    status: dict[str, Any],
    dataset_sha: str,
    settings: Settings,
    directory: Path,
) -> int:
    candidate = report.pop("candidate")
    evidence = {"temperature": candidate["temperature"], "metrics": candidate["metrics"]}
    if not candidate["quality_passed"]:
        print(
            json.dumps(
                {
                    **status,
                    "status": "NOT_READY",
                    "reason_code": "MODEL_QUALITY_REJECTED",
                    "quality_status": "DEGRADED",
                    "calibration": evidence,
                },
                allow_nan=False,
            )
        )
        return 1
    created = int(time())
    data_end = report["last_decision_utc"]
    expiry = data_end + settings.model_ttl_seconds
    if report["as_of_utc"] > created:
        raise ValueError("MODEL_TRAINING_CUTOFF_IN_FUTURE")
    if expiry <= created:
        raise ValueError("MODEL_TRAINING_DATA_EXPIRED")
    artifact = {
        "artifact_schema": "1.0",
        "class_order": list(CLASSES),
        "feature_schema_sha256": feature_hash(),
        "dataset_sha256": dataset_sha,
        "settings_sha256": digest(settings.to_dict()),
        "training_config_sha256": training_config_hash(settings),
        "source": [report["provider"], report["server"], report["symbol"], "M15", report["point"]],
        "train_start_utc": report["holdout"]["train_start_utc"],
        "train_end_utc": report["holdout"]["train_end_utc"],
        "data_end_utc": data_end,
        "generated_utc": created,
        "expires_utc": expiry,
        "forest": candidate["forest"],
        "drift_reference": candidate["drift_reference"],
        "training_report": report,
        **evidence,
    }
    version = publish_model(directory, artifact)
    print(
        json.dumps(
            {
                **status,
                "status": "REGISTERED",
                "quality_status": "VALID",
                "model_version": version,
                "expiry_utc": expiry,
                "calibration": evidence,
            },
            allow_nan=False,
        )
    )
    return 0


def _predict(args: argparse.Namespace, settings: Settings) -> int:
    status = {"mode": "SIGNAL_ONLY", "execution_available": False}
    try:
        if args.history is None:
            raise ValueError("MODEL_HISTORY_REQUIRED")
        history = load_inference_history(args.history)
        result = predict_latest(
            history,
            directory=args.registry,
            version=args.model_version,
            now_utc=int(time()),
            settings=settings,
        )
    except ValueError as exc:
        print(
            json.dumps(
                {
                    **status,
                    "status": "NOT_READY",
                    "action": "WAIT",
                    "quality_status": "DEGRADED",
                    "reason_code": str(exc),
                    "require_ai": settings.require_ai,
                }
            )
        )
        return 1
    print(json.dumps({**status, **result}, allow_nan=False))
    return 0


def _run_bridge(args: argparse.Namespace, settings: Settings) -> int:
    status = {"mode": "SIGNAL_ONLY", "execution_available": False, "action": "WAIT"}
    if not args.once:
        print(json.dumps({**status, "status": "NOT_READY", "reason_code": "BRIDGE_ONCE_REQUIRED"}))
        return 2
    audit_context = None
    bar = 0
    reason = "BRIDGE_FAILURE"
    try:
        with bridge_session(settings.symbol, settings.history_policy()) as terminal:
            common, login, server, read_bar = terminal
            path = common / signal_filename(login, server, settings.symbol)
            audit_context = common / "Aurum" / "audit", login, path.stem
            with publication(path):
                if args.history is None:
                    raise ValueError("MODEL_HISTORY_REQUIRED")
                history = load_inference_history(args.history)
                candle, point = read_bar()
                bar = candle.time
                m15 = history["M15"]
                if (m15.provider, m15.server, m15.symbol, m15.point) != (
                    "MetaTrader5",
                    server,
                    settings.symbol,
                    point,
                ):
                    raise ValueError("BRIDGE_HISTORY_SOURCE_MISMATCH")
                if not m15.bars or m15.bars[-1] != candle:
                    raise ValueError("BRIDGE_HISTORY_BAR_MISMATCH")
                result = predict_latest(
                    history,
                    directory=args.registry,
                    version=args.model_version,
                    now_utc=int(time()),
                    settings=settings,
                )
                if read_bar() != (candle, point):
                    raise ValueError("BRIDGE_BAR_CHANGED")
                model_expiry = result["expiry_utc"]
                result["expiry_utc"] = min(
                    model_expiry, bar + BAR_SECONDS + settings.signal_ttl_seconds
                )
                context = BridgeContext(
                    login,
                    server,
                    settings.symbol,
                    bar,
                    int(time()),
                    args.model_version,
                    model_expiry,
                    settings.signal_ttl_seconds,
                )
                replace_signal(path, encode_signal(result, context))
                if int(time()) >= result["expiry_utc"]:
                    raise ValueError("BRIDGE_STALE")
        reason = "BRIDGE_PUBLISHED"
    except (OSError, ValueError) as exc:
        reason = "BRIDGE_IO" if isinstance(exc, OSError) else str(exc)
        print(json.dumps({**status, "status": "NOT_READY", "reason_code": reason}))
        return 1
    finally:
        if audit_context is not None:
            directory, audit_login, scope = audit_context
            try:
                record_bridge(
                    directory,
                    login=audit_login,
                    scope=scope,
                    symbol=settings.symbol,
                    model=args.model_version,
                    bar=bar,
                    now=int(time()),
                    reason=reason,
                    published=reason == "BRIDGE_PUBLISHED",
                )
            except (OSError, ValueError):
                print("AURUM_AUDIT | AUDIT_WRITE_FAILED", file=sys.stderr)
    print(json.dumps({**status, "status": "PUBLISHED", "reason_code": "BRIDGE_PUBLISHED"}))
    return 0


def _research(args: argparse.Namespace, settings: Settings) -> int:
    status = {"mode": "SIGNAL_ONLY", "execution_available": False, "action": "WAIT"}
    try:
        dataset = load_research_input(args.dataset)
        report = evaluate_history(
            dataset.history,
            dataset.rules,
            as_of_utc=dataset.as_of_utc,
            settings=settings,
            folds=args.folds,
            validation_bars=args.validation_bars,
            holdout_bars=args.holdout_bars,
            embargo_bars=args.embargo_bars,
            build_candidate=args.command == "train" and args.register,
            include_oos=getattr(args, "include_oos", False),
        )
        if args.command == "train" and args.register:
            return _register(report, status, dataset.sha256, settings, args.registry)
        print(
            json.dumps(
                {
                    **status,
                    "status": "EVALUATED",
                    "dataset_sha256": dataset.sha256,
                    "settings_sha256": sha256(
                        json.dumps(settings.to_dict(), sort_keys=True).encode("utf-8")
                    ).hexdigest(),
                    "rules_replay_source": dataset.rules_source,
                    "cost_assumptions": dataset.costs,
                    "report": report,
                },
                indent=2,
                allow_nan=False,
            )
        )
    except ValueError as exc:
        print(json.dumps({**status, "status": "NOT_READY", "reason_code": str(exc)}))
        return 1
    return 0


def _write_backtest_report(path: Path, payload: str) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(payload + "\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            with suppress(OSError):
                temporary.unlink(missing_ok=True)


def _backtest(args: argparse.Namespace, settings: Settings) -> int:
    status = {"mode": "SIGNAL_ONLY", "execution_available": False, "action": "WAIT"}
    try:
        replay, payload = load_replay(args.dataset, settings)
        inputs = [args.dataset, args.config]
        if args.oos is not None:
            inputs.append(args.oos)
        if args.output is not None and args.output.resolve() in {path.resolve() for path in inputs}:
            raise ValueError("BACKTEST_OUTPUT_IS_INPUT")
        oos_sha = verify_oos_replay(args.oos, replay) if args.oos is not None else None
        report = run_backtest(replay, settings)
        result = json.dumps(
            {
                **status,
                "status": "BACKTESTED",
                "dataset_sha256": sha256(payload).hexdigest(),
                "oos_report_sha256": oos_sha,
                "settings_sha256": digest(settings.to_dict()),
                "report": report,
            },
            indent=2,
            allow_nan=False,
        )
        if args.output is not None:
            _write_backtest_report(args.output, result)
    except (OSError, ValueError, ArithmeticError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) else "BACKTEST_OUTPUT_OR_NUMERIC_INVALID"
        if not reason.startswith(("BACKTEST_", "RESEARCH_", "DATA_", "SYMBOL_")):
            reason = "BACKTEST_INPUT_OR_NUMERIC_INVALID"
        print(json.dumps({**status, "status": "NOT_READY", "reason_code": reason}))
        return 1
    print(result)
    return 0


def _benchmark(args: argparse.Namespace, settings: Settings) -> int:
    status = {"mode": "SIGNAL_ONLY", "execution_available": False, "action": "WAIT"}
    try:
        report = run_benchmark(args.dataset, settings, args.output, args.config)
        result = json.dumps(
            {**status, "status": "BENCHMARKED", "report": report}, indent=2, allow_nan=False
        )
        if args.output is not None:
            _write_backtest_report(args.output, result)
    except (OSError, ValueError, ArithmeticError) as exc:
        reason = str(exc)
        if not reason.startswith(("BENCHMARK_", "BACKTEST_", "RESEARCH_", "DATA_", "RULES_")):
            reason = "BENCHMARK_INPUT_OUTPUT_OR_NUMERIC_INVALID"
        print(json.dumps({**status, "status": "NOT_READY", "reason_code": reason}))
        return 1
    print(result)
    return 0


def _export_signals(args: argparse.Namespace, settings: Settings) -> int:
    status = {"mode": "SIGNAL_ONLY", "execution_available": False, "action": "WAIT"}
    try:
        if args.output.resolve() in {args.oos.resolve(), args.config.resolve()}:
            raise ValueError("REPLAY_OUTPUT_IS_INPUT")
        payload, model, rows = encode_replay(args.oos, args.fold, settings)
        checksum = sha256(payload).hexdigest()
        replace_signal(args.output, payload)
    except (OSError, ValueError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) else "REPLAY_IO"
        print(json.dumps({**status, "status": "NOT_READY", "reason_code": reason}))
        return 1
    print(
        json.dumps(
            {
                **status,
                "status": "EXPORTED",
                "model_version": model,
                "sha256": checksum,
                "rows": rows,
                "tester_file": f"Aurum_oos_{checksum}.csv",
            }
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aurum MT5 — scaffolding SIGNAL ONLY")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in (
        "doctor",
        "fetch-data",
        "show-config",
        "predict",
        "run",
        "backtest",
        "benchmark",
        "export-signals",
        *RESEARCH,
    ):
        sub = commands.add_parser(name)
        sub.add_argument("--config", type=Path, default=Path("config/default.yaml"))
        sub.add_argument("--symbol")
        if name == "doctor":
            sub.add_argument("--offline", action="store_true")
        if name in ("predict", "run"):
            sub.add_argument("--once", action="store_true")
        if name in ("train", "predict", "run"):
            sub.add_argument("--registry", type=Path, default=REGISTRY)
        if name == "train":
            sub.add_argument("--register", action="store_true")
        if name in ("predict", "run"):
            sub.add_argument("--history", type=Path)
            sub.add_argument("--model-version")
        if name == "fetch-data":
            sub.add_argument("--bars", type=int, default=10000)
            sub.add_argument("--timeframe", choices=TIMEFRAME_SECONDS)
        if name in RESEARCH:
            sub.add_argument("--dataset", type=Path, required=True)
            sub.add_argument("--folds", type=int, default=3)
            sub.add_argument("--validation-bars", type=int, default=256)
            sub.add_argument("--holdout-bars", type=int, default=256)
            sub.add_argument("--embargo-bars", type=int)
        if name == "evaluate":
            sub.add_argument("--include-oos", action="store_true")
        if name in ("backtest", "benchmark"):
            sub.add_argument("--dataset", type=Path, required=True)
            sub.add_argument("--output", type=Path)
        if name == "backtest":
            sub.add_argument("--oos", type=Path)
        if name == "export-signals":
            sub.add_argument("--oos", type=Path, required=True)
            sub.add_argument("--fold", default="holdout")
            sub.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        settings = load_config(args.config)
        if args.symbol is not None:
            settings = replace(settings, symbol=args.symbol)
    except (OSError, ValueError) as exc:
        if args.command == "benchmark":
            print(
                json.dumps(
                    {
                        "mode": "SIGNAL_ONLY",
                        "execution_available": False,
                        "action": "WAIT",
                        "status": "NOT_READY",
                        "reason_code": "BENCHMARK_CONFIG_INVALID",
                    }
                )
            )
            return 1
        print(json.dumps({"status": "ERROR", "reason": str(exc)}, ensure_ascii=False))
        return 2
    if args.command == "show-config":
        print(json.dumps(settings.to_dict(), indent=2))
        return 0
    if args.command in RESEARCH:
        return _research(args, settings)
    if args.command == "backtest":
        return _backtest(args, settings)
    if args.command == "benchmark":
        return _benchmark(args, settings)
    if args.command == "predict":
        return _predict(args, settings)
    if args.command == "run":
        return _run_bridge(args, settings)
    if args.command == "export-signals":
        return _export_signals(args, settings)
    status = {
        "version": __version__,
        "python": platform.python_version(),
        "mode": "SIGNAL_ONLY",
        "execution_available": False,
        "action": "WAIT",
    }
    if args.command == "doctor" and args.offline:
        status.update({"status": "OFFLINE", "reason_code": "BROKER_NOT_CHECKED"})
    else:
        try:
            if args.command == "fetch-data":
                status.update(
                    fetch_history(
                        settings.symbol,
                        args.timeframe or settings.timeframe,
                        args.bars,
                        policy=settings.history_policy(),
                    )
                )
            else:
                status.update(diagnose(settings.symbol, policy=settings.history_policy()))
        except Exception:
            status.update({"status": "NOT_READY", "reason_code": "MT5_DIAGNOSTICS_FAILED"})
    print(json.dumps(status, indent=2, ensure_ascii=False, allow_nan=False))
    if status["status"] == "ERROR":
        return 2
    return 0 if status["status"] in ("OFFLINE", "CONNECTED", "READY") else 1


if __name__ == "__main__":
    raise SystemExit(main())
