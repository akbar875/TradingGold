"""Content-addressed JSON forests. Loading never imports or deserializes Python objects."""

import json
import os
import re
from hashlib import sha256
from math import inf
from pathlib import Path
from struct import pack, unpack
from tempfile import NamedTemporaryFile
from typing import Any

from aurum.config import Settings
from aurum.contracts import FEATURE_SCHEMA_VERSION
from aurum.features import FEATURE_COLUMNS
from aurum.model_quality import CLASSES, TEMPERATURES, check_probabilities, is_number

_MAX_BYTES = 32 * 1024 * 1024
_DIGEST = re.compile(r"[0-9a-f]{64}")


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value: Any) -> str:
    return sha256(canonical(value)).hexdigest()


def feature_hash() -> str:
    return digest([FEATURE_SCHEMA_VERSION, FEATURE_COLUMNS])


def training_config_hash(settings: Settings) -> str:
    return digest(
        [
            settings.feature_schema_version,
            settings.label_horizon_bars,
            settings.label_barrier_atr,
            settings.random_seed,
            settings.history_max_bar_move_percent,
            settings.history_session_closures_utc,
        ]
    )


def export_forest(estimator: Any) -> list[list[list[float]]]:
    indices = [list(estimator.classes_).index(action) for action in CLASSES]
    forest = []
    for fitted in estimator.estimators_:
        tree = fitted.tree_
        nodes: list[list[float]] = []
        for index in range(tree.node_count):
            left = int(tree.children_left[index])
            if left == -1:
                values = tree.value[index][0]
                total = float(sum(values))
                nodes.append([float(values[column]) / total for column in indices])
            else:
                nodes.append(
                    [
                        int(tree.feature[index]),
                        float(tree.threshold[index]),
                        left,
                        int(tree.children_right[index]),
                    ]
                )
        forest.append(nodes)
    return forest


def _check_forest(forest: Any) -> None:
    if not isinstance(forest, list) or not 1 <= len(forest) <= 240:
        raise ValueError("MODEL_FOREST_INVALID")
    for tree in forest:
        if not isinstance(tree, list) or not 1 <= len(tree) <= 1023:
            raise ValueError("MODEL_TREE_INVALID")
        for index, node in enumerate(tree):
            if isinstance(node, list) and len(node) == 3:
                check_probabilities(node)
                continue
            if not isinstance(node, list) or len(node) != 4:
                raise ValueError("MODEL_TREE_INVALID")
            feature, cutoff, left, right = node
            if (
                type(feature) is not int
                or not 0 <= feature < len(FEATURE_COLUMNS)
                or not is_number(cutoff, -inf, inf)
                or any(
                    type(child) is not int or not index < child < len(tree)
                    for child in (left, right)
                )
                or left == right
            ):
                raise ValueError("MODEL_TREE_INVALID")


def forest_probabilities(
    forest: list[list[list[Any]]], features: tuple[float, ...]
) -> tuple[float, ...]:
    # The sklearn tree compares float32 inputs to its double precision thresholds.
    values = tuple(unpack("f", pack("f", value))[0] for value in features)
    if not all(is_number(value, -inf, inf) for value in values):
        raise ValueError("MODEL_FEATURE_VALUES_INVALID")
    totals = [0.0] * len(CLASSES)
    for tree in forest:
        node = tree[0]
        while len(node) == 4:
            feature, cutoff, left, right = node
            node = tree[left if values[feature] <= cutoff else right]
        for column, probability in enumerate(node):
            totals[column] += probability
    return tuple(total / len(forest) for total in totals)


def _check_manifest(artifact: Any) -> None:
    if not isinstance(artifact, dict) or artifact.get("artifact_schema") != "1.0":
        raise ValueError("MODEL_SCHEMA_UNSUPPORTED")
    if artifact.get("feature_schema_sha256") != feature_hash() or artifact.get(
        "class_order"
    ) != list(CLASSES):
        raise ValueError("MODEL_FEATURE_SCHEMA_MISMATCH")
    for name in ("dataset_sha256", "settings_sha256", "training_config_sha256"):
        if not isinstance(artifact[name], str) or not _DIGEST.fullmatch(artifact[name]):
            raise ValueError("MODEL_METADATA_INVALID")
    fit_start, fit_end, data_end, created, expiry = (
        artifact[name]
        for name in (
            "train_start_utc",
            "train_end_utc",
            "data_end_utc",
            "generated_utc",
            "expires_utc",
        )
    )
    if (
        any(type(value) is not int for value in (fit_start, fit_end, data_end, created, expiry))
        or not 0 <= fit_start <= fit_end < data_end <= created < expiry
        or not is_number(artifact["temperature"], 0.5, 3)
        or artifact["temperature"] not in TEMPERATURES
    ):
        raise ValueError("MODEL_METADATA_INVALID")
    source = artifact["source"]
    if (
        not isinstance(source, list)
        or len(source) != 5
        or not all(isinstance(value, str) and value.strip() for value in source[:3])
        or source[3] != "M15"
        or not is_number(source[4], 0, inf)
        or source[4] == 0
    ):
        raise ValueError("MODEL_SOURCE_INVALID")
    drift = artifact["drift_reference"]
    if not isinstance(drift, list) or len(drift) != len(FEATURE_COLUMNS):
        raise ValueError("MODEL_DRIFT_REFERENCE_INVALID")
    for pair in drift:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("MODEL_DRIFT_REFERENCE_INVALID")
        mean, deviation = pair
        if not is_number(mean, -inf, inf) or not is_number(deviation, 0, inf):
            raise ValueError("MODEL_DRIFT_REFERENCE_INVALID")
    _check_forest(artifact["forest"])


def publish_model(directory: Path, artifact: dict[str, Any]) -> str:
    # Validate and publish the same immutable byte sequence on retry or concurrent writes.
    payload = canonical(artifact)
    if len(payload) > _MAX_BYTES:
        raise ValueError("MODEL_ARTIFACT_TOO_LARGE")
    _check_manifest(artifact)
    version = sha256(payload).hexdigest()
    temporary = None
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=directory, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, directory / f"{version}.json")
    except OSError as exc:
        raise ValueError("MODEL_REGISTRY_WRITE_FAILED") from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return version


def load_model(directory: Path, version: str | None) -> dict[str, Any]:
    if version is None:
        raise ValueError("MODEL_MISSING")
    if not _DIGEST.fullmatch(version):
        raise ValueError("MODEL_VERSION_INVALID")
    try:
        with (directory / f"{version}.json").open("rb") as handle:
            payload = handle.read(_MAX_BYTES + 1)
    except FileNotFoundError as exc:
        raise ValueError("MODEL_MISSING") from exc
    except OSError as exc:
        raise ValueError("MODEL_UNREADABLE") from exc
    if len(payload) > _MAX_BYTES or sha256(payload).hexdigest() != version:
        raise ValueError("MODEL_INTEGRITY_INVALID")
    try:
        artifact = json.loads(payload)
        if canonical(artifact) != payload:
            raise ValueError("MODEL_METADATA_INVALID")
        _check_manifest(artifact)
    except (
        UnicodeError,
        KeyError,
        TypeError,
        OverflowError,
        RecursionError,
        json.JSONDecodeError,
    ) as exc:
        raise ValueError("MODEL_METADATA_INVALID") from exc
    assert isinstance(artifact, dict)
    return artifact
