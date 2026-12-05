"""Fit and evaluate an offline three-class Random Forest baseline."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from importlib import import_module
from statistics import mean, pstdev
from typing import Any

from aurum.config import Settings
from aurum.contracts import Action, FeatureRow, HistorySeries
from aurum.labels import TrainingLabelBatch, build_training_labels
from aurum.model_quality import (
    CLASSES,
    TEMPERATURES,
    brier,
    calibrate,
    choose_action,
    quality_passes,
)
from aurum.model_registry import digest, export_forest
from aurum.walk_forward import Split, walk_forward_splits

MODEL_PARAMETERS = {
    "n_estimators": 240,
    "max_depth": 9,
    "min_samples_leaf": 15,
    "class_weight": "balanced_subsample",
    "n_jobs": 1,
}


@dataclass(frozen=True)
class Example:
    decision_utc: int
    horizon_end_utc: int
    target: Action
    values: tuple[float, ...]


@dataclass(frozen=True)
class SplitEvaluation:
    report: dict[str, Any]
    training: list[Example]
    probabilities: list[tuple[float, ...]]
    actual: list[Action]


def _examples(batch: TrainingLabelBatch) -> dict[int, Example]:
    return {
        index: Example(
            feature.decision_utc,
            label.horizon_end_utc,
            label.target,
            tuple(feature.values[column] for column in batch.features.columns),
        )
        for index, (feature, label) in enumerate(
            zip(batch.features.rows, batch.labels, strict=True)
        )
        if feature.values is not None
        and label.target is not None
        and label.horizon_end_utc is not None
    }


def _counts(actions: Sequence[Action]) -> dict[Action, int]:
    counts = Counter(actions)
    return {action: counts[action] for action in CLASSES}


def _metrics(actual: Sequence[Action], predicted: Sequence[Action]) -> dict[str, Any]:
    pairs = Counter(zip(actual, predicted, strict=True))
    support = _counts(actual)
    predictions = _counts(predicted)
    recall = {
        action: pairs[action, action] / support[action] if support[action] else None
        for action in CLASSES
    }
    defined_recall = [value for value in recall.values() if value is not None]
    return {
        "confusion_matrix": [[pairs[a, p] for p in CLASSES] for a in CLASSES],
        "support": support,
        "predicted": predictions,
        "precision": {
            action: pairs[action, action] / predictions[action] if predictions[action] else None
            for action in CLASSES
        },
        "recall": recall,
        "balanced_accuracy": sum(defined_recall) / len(defined_recall),
        "directional_coverage": (predictions[Action.BUY] + predictions[Action.SELL]) / len(actual),
    }


def _evaluate_split(
    split: Split,
    decisions: Sequence[int],
    examples: Mapping[int, Example],
    rules: Mapping[int, Action],
    estimator: Any,
    replay_features: Sequence[FeatureRow] | None = None,
    columns_order: Sequence[str] = (),
) -> SplitEvaluation:
    start = decisions[split.evaluation.start]
    training = [examples[index] for index in split.train if index in examples]
    legal = [row for row in training if row.horizon_end_utc < start]
    testing = [examples[index] for index in split.evaluation if index in examples]
    boundary = split.next_decision_utc
    scored = [row for row in testing if boundary is None or row.horizon_end_utc < boundary]
    training_targets = [row.target for row in legal]
    if not all(_counts(training_targets).values()):
        raise ValueError(f"TRAIN_CLASSES_INSUFFICIENT: {split.name}")
    if not scored:
        raise ValueError(f"EVALUATION_EMPTY: {split.name}")
    if any(row.decision_utc not in rules for row in scored):
        raise ValueError(f"RULES_REPLAY_INCOMPLETE: {split.name}")

    estimator.fit([row.values for row in legal], training_targets)
    raw = estimator.predict_proba([row.values for row in scored])
    columns = {action: list(estimator.classes_).index(action) for action in CLASSES}
    actual = [row.target for row in scored]
    rules_only = [rules[row.decision_utc] for row in scored]
    probabilities = [tuple(float(row[columns[action]]) for action in CLASSES) for row in raw]
    ml_only = [choose_action(row) for row in probabilities]
    combined = [
        rule if rule == ml else Action.WAIT for rule, ml in zip(rules_only, ml_only, strict=True)
    ]
    ml_metrics = _metrics(actual, ml_only) | {"multiclass_brier": brier(probabilities, actual)}
    report = {
        "name": split.name,
        "train_start_utc": legal[0].decision_utc,
        "train_end_utc": legal[-1].decision_utc,
        "train_max_horizon_end_utc": max(row.horizon_end_utc for row in legal),
        "evaluation_start_utc": start,
        "evaluation_end_utc": decisions[split.evaluation.stop - 1],
        "evaluation_label_cutoff_exclusive_utc": boundary,
        "train_rows": len(legal),
        "train_label_balance": _counts(training_targets),
        "train_purged_rows": len(training) - len(legal),
        "embargo_bars": len(split.embargo),
        "evaluation_bars": len(split.evaluation),
        "evaluation_masked_rows": len(split.evaluation) - len(testing),
        "evaluation_boundary_rows": len(testing) - len(scored),
        "evaluation_rows": len(scored),
        "data_coverage": len(scored) / len(split.evaluation),
        "comparisons": {
            "rules_only": _metrics(actual, rules_only),
            "ml_only": ml_metrics,
            "rules_plus_ml": _metrics(actual, combined),
            "wait": _metrics(actual, [Action.WAIT] * len(actual)),
        },
    }
    if replay_features is not None:
        report["oos_replay"] = _oos_replay(
            replay_features[split.evaluation.start : split.evaluation.stop],
            columns_order,
            estimator,
            columns,
        )
    return SplitEvaluation(report, legal, probabilities, actual)


def _oos_replay(
    features: Sequence[FeatureRow],
    feature_columns: Sequence[str],
    estimator: Any,
    class_columns: Mapping[Action, int],
) -> dict[str, Any]:
    ready = [
        tuple(feature.values[column] for column in feature_columns)
        for feature in features
        if feature.values is not None
    ]
    probabilities = iter(estimator.predict_proba(ready))
    rows = []
    for feature in features:
        valid = feature.values is not None
        raw = next(probabilities) if valid else None
        values = (
            [float(raw[class_columns[action]]) for action in CLASSES] if raw is not None else []
        )
        rows.append(
            {
                "decision_utc": feature.decision_utc,
                "ml": choose_action(values) if valid else Action.WAIT,
                "ai_status": "VALID" if valid else "INVALID",
                "probabilities": values,
            }
        )
    return {
        "model_version": digest(export_forest(estimator)),
        "decisions": rows,
    }


def _candidate(
    evaluations: list[SplitEvaluation], estimator: Any, settings: Settings
) -> dict[str, Any]:
    development = evaluations[:-1]
    actual = [target for fold in development for target in fold.actual]
    probabilities = [row for fold in development for row in fold.probabilities]
    support = _counts(actual)
    if min(support.values()) < settings.model_min_holdout_per_class:
        raise ValueError("MODEL_CALIBRATION_SUPPORT_INSUFFICIENT")
    scores = {
        value: brier([calibrate(row, value) for row in probabilities], actual)
        for value in TEMPERATURES
    }
    temperature = min(TEMPERATURES, key=lambda value: (scores[value], abs(1 - value)))
    holdout = evaluations[-1]
    prior = tuple(
        holdout.report["train_label_balance"][action] / len(holdout.training) for action in CLASSES
    )
    calibrated = [calibrate(row, temperature) for row in holdout.probabilities]
    metrics = {
        "support": _counts(holdout.actual),
        "calibration_support": support,
        "calibration_brier": scores[temperature],
        "balanced_accuracy": _metrics(holdout.actual, [choose_action(row) for row in calibrated])[
            "balanced_accuracy"
        ],
        "data_coverage": holdout.report["data_coverage"],
        "raw_brier": brier(holdout.probabilities, holdout.actual),
        "calibrated_brier": brier(calibrated, holdout.actual),
        "prior_brier": brier([prior] * len(holdout.actual), holdout.actual),
    }
    valid = quality_passes(metrics, settings)
    result = {"temperature": temperature, "metrics": metrics, "quality_passed": valid}
    if not valid:
        return result
    return result | {
        "drift_reference": [
            [mean(column), pstdev(column)]
            for column in zip(*(row.values for row in holdout.training), strict=True)
        ],
        "forest": export_forest(estimator),
    }


def evaluate_history(
    history: Mapping[str, HistorySeries],
    rules: Mapping[int, Action],
    *,
    as_of_utc: int,
    settings: Settings,
    folds: int,
    validation_bars: int,
    holdout_bars: int,
    embargo_bars: int | None = None,
    build_candidate: bool = False,
    include_oos: bool = False,
) -> dict[str, Any]:
    """Fit a fresh model per fold and once on development data for final OOS evaluation."""
    if settings.random_seed >= 2**32:
        raise ValueError("TRAIN_SEED_INVALID")
    if any(
        type(time) is not int or not isinstance(action, Action) for time, action in rules.items()
    ):
        raise ValueError("RULES_REPLAY_INVALID")
    batch = build_training_labels(history, as_of_utc=as_of_utc, settings=settings)
    if batch.features.symbol != settings.symbol:
        raise ValueError("TRAIN_SYMBOL_MISMATCH")
    decisions = [row.decision_utc for row in batch.features.rows]
    if not rules.keys() <= set(decisions):
        raise ValueError("RULES_REPLAY_TIMELINE_MISMATCH")
    splits = walk_forward_splits(
        decisions,
        folds=folds,
        validation_bars=validation_bars,
        holdout_bars=holdout_bars,
        embargo_bars=batch.horizon_bars if embargo_bars is None else embargo_bars,
    )
    try:
        library = import_module("sklearn")
        classifier = import_module("sklearn.ensemble").RandomForestClassifier
    except ImportError as exc:
        raise ValueError("TRAIN_ML_DEPENDENCY_MISSING") from exc

    parameters = MODEL_PARAMETERS | {"random_state": settings.random_seed}
    examples = _examples(batch)
    fitted = classifier(**parameters)
    evaluations = [
        _evaluate_split(
            split,
            decisions,
            examples,
            rules,
            fitted if split.name == "holdout" else classifier(**parameters),
            batch.features.rows if include_oos else None,
            batch.features.columns,
        )
        for split in splits
    ]
    report = {
        "report_schema_version": "1.0",
        "model": "RandomForestClassifier",
        "scikit_learn_version": library.__version__,
        "parameters": parameters,
        "feature_schema_version": batch.features.schema_version,
        "feature_columns": batch.features.columns,
        "label_schema_version": batch.schema_version,
        "label_horizon_bars": batch.horizon_bars,
        "label_barrier_atr": batch.barrier_atr,
        "split_config": {
            "folds": folds,
            "validation_bars": validation_bars,
            "holdout_bars": holdout_bars,
            "embargo_bars": len(splits[0].embargo),
        },
        "class_order": CLASSES,
        "provider": batch.features.provider,
        "server": batch.features.server,
        "symbol": batch.features.symbol,
        "point": batch.features.point,
        "as_of_utc": as_of_utc,
        "first_decision_utc": decisions[0],
        "last_decision_utc": decisions[-1],
        "closed_m15_bars": len(decisions),
        "eligible_labeled_rows": len(examples),
        "label_balance": _counts([row.target for row in examples.values()]),
        "label_reason_counts": dict(Counter(row.reason_code for row in batch.labels)),
        "folds": [evaluation.report for evaluation in evaluations[:-1]],
        "holdout": evaluations[-1].report,
    }
    if build_candidate:
        report["candidate"] = _candidate(evaluations, fitted, settings)
    return report
