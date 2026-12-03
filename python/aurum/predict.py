"""Read-only inference on a validated M15 decision and an explicitly pinned model."""

from collections.abc import Mapping
from math import inf
from pathlib import Path
from statistics import mean
from typing import Any

from aurum.config import Settings
from aurum.contracts import HistorySeries
from aurum.data_quality import TIMEFRAME_SECONDS
from aurum.features import FEATURE_COLUMNS, CausalFeatureBuilder
from aurum.model_quality import CLASSES, calibrate, choose_action, is_number, quality_passes
from aurum.model_registry import forest_probabilities, load_model, training_config_hash


def predict_latest(
    history: Mapping[str, HistorySeries],
    *,
    directory: Path,
    version: str | None,
    now_utc: int,
    settings: Settings,
) -> dict[str, Any]:
    if type(now_utc) is not int or now_utc < 0:
        raise ValueError("MODEL_CLOCK_INVALID")
    artifact = load_model(directory, version)
    if now_utc < artifact["generated_utc"]:
        raise ValueError("MODEL_GENERATED_IN_FUTURE")
    expiry = min(artifact["expires_utc"], artifact["data_end_utc"] + settings.model_ttl_seconds)
    if now_utc >= expiry:
        raise ValueError("MODEL_EXPIRED")
    if artifact["training_config_sha256"] != training_config_hash(settings):
        raise ValueError("MODEL_TRAINING_CONFIG_MISMATCH")
    try:
        valid = quality_passes(artifact["metrics"], settings)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("MODEL_METRICS_INVALID") from exc
    if not valid:
        raise ValueError("MODEL_QUALITY_REJECTED")

    batch = CausalFeatureBuilder().build(
        history, as_of_utc=now_utc, policy=settings.history_policy()
    )
    source = [batch.provider, batch.server, batch.symbol, settings.timeframe, batch.point]
    if source != artifact["source"] or batch.symbol != settings.symbol:
        raise ValueError("MODEL_SOURCE_MISMATCH")
    bar_seconds = TIMEFRAME_SECONDS["M15"]
    expected_close = now_utc // bar_seconds * bar_seconds
    if not batch.rows or batch.rows[-1].decision_utc != expected_close:
        raise ValueError("MODEL_BAR_STALE")
    row = batch.rows[-1]
    if row.decision_utc < artifact["data_end_utc"]:
        raise ValueError("MODEL_BAR_PRECEDES_EVALUATION")
    if row.values is None:
        raise ValueError(f"MODEL_FEATURES_UNAVAILABLE: {row.reason_code}")

    recent = batch.rows[-settings.model_drift_window :]
    if len(recent) < settings.model_drift_window or any(bar.values is None for bar in recent):
        raise ValueError("MODEL_DRIFT_HISTORY_INSUFFICIENT")
    recent_values = [bar.values for bar in recent if bar.values is not None]
    for column, (centre, deviation) in zip(
        FEATURE_COLUMNS, artifact["drift_reference"], strict=True
    ):
        current = mean(values[column] for values in recent_values)
        distance = abs(current - centre) / max(deviation, 1e-9)
        if not is_number(distance, 0, inf) or distance > settings.model_max_drift_z:
            raise ValueError("MODEL_DRIFT_DETECTED")
    try:
        raw = forest_probabilities(
            artifact["forest"], tuple(row.values[column] for column in FEATURE_COLUMNS)
        )
    except OverflowError as exc:
        raise ValueError("MODEL_FEATURE_VALUES_INVALID") from exc
    values = calibrate(raw, artifact["temperature"])
    return {
        "status": "PREDICTED",
        "action": choose_action(values),
        "reason_code": "MODEL_PREDICTED",
        "quality_status": "VALID",
        "model_version": version,
        "symbol": batch.symbol,
        "server": batch.server,
        "timeframe": settings.timeframe,
        "bar_open_time_utc": row.bar_open_utc,
        "generated_at_utc": now_utc,
        "expiry_utc": min(
            expiry, now_utc + settings.signal_ttl_seconds, row.decision_utc + bar_seconds
        ),
        **{f"p_{label.lower()}": value for label, value in zip(CLASSES, values, strict=True)},
    }
