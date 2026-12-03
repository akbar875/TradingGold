"""Foundation CLI. Unavailable product commands fail explicitly, never simulate."""

import argparse
import json
import platform
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from aurum import __version__
from aurum.config import Settings, load_config
from aurum.data_quality import TIMEFRAME_SECONDS
from aurum.mt5_client import diagnose, fetch_history
from aurum.research_input import load_research_input
from aurum.train import evaluate_history

RESEARCH = ("train", "evaluate")
PENDING = {
    "predict": "AU-020/AU-021",
    "run": "AU-020/AU-021",
    "backtest": "AU-023",
    "export-signals": "AU-024",
}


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
        )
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aurum MT5 — scaffolding SIGNAL ONLY")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("doctor", "fetch-data", "show-config", *RESEARCH, *PENDING):
        sub = commands.add_parser(name)
        sub.add_argument("--config", type=Path, default=Path("config/default.yaml"))
        sub.add_argument("--symbol")
        if name == "doctor":
            sub.add_argument("--offline", action="store_true")
        if name in ("predict", "run"):
            sub.add_argument("--once", action="store_true")
        if name == "fetch-data":
            sub.add_argument("--bars", type=int, default=10000)
            sub.add_argument("--timeframe", choices=TIMEFRAME_SECONDS)
        if name in RESEARCH:
            sub.add_argument("--dataset", type=Path, required=True)
            sub.add_argument("--folds", type=int, default=3)
            sub.add_argument("--validation-bars", type=int, default=256)
            sub.add_argument("--holdout-bars", type=int, default=256)
            sub.add_argument("--embargo-bars", type=int)
    args = parser.parse_args(argv)
    try:
        settings = load_config(args.config)
        if args.symbol is not None:
            settings = replace(settings, symbol=args.symbol)
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "ERROR", "reason": str(exc)}, ensure_ascii=False))
        return 2
    if args.command == "show-config":
        print(json.dumps(settings.to_dict(), indent=2))
        return 0
    if args.command in RESEARCH:
        return _research(args, settings)
    if args.command in PENDING:
        print(
            json.dumps(
                {
                    "status": "NOT_IMPLEMENTED",
                    "issue": PENDING[args.command],
                    "action": "WAIT",
                    "execution_available": False,
                }
            )
        )
        return 2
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
