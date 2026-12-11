"""Evaluate a deep MLP and two baselines on chronologically split Exness archives."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, log_loss
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

LOOKBACK = 24
HORIZON = 15
CLASSES = np.array([-1, 0, 1])


def read_minutes(path: Path) -> dict[int, list[float]]:
    minutes: dict[int, list[float]] = {}
    with ZipFile(path) as archive:
        (member,) = archive.infolist()
        if not member.filename.lower().endswith(".csv") or member.file_size > 80_000_000:
            raise ValueError(f"Expected one daily CSV in {path.name}")
        with archive.open(member) as entry, io.TextIOWrapper(entry, encoding="utf-8-sig") as text:
            rows = csv.DictReader(text)
            previous = ""
            for row in rows:
                stamp = row["Timestamp"]
                bid, ask = float(row["Bid"]), float(row["Ask"])
                if (
                    row["Symbol"] != "XAUUSDm"
                    or not stamp.endswith("Z")
                    or stamp < previous
                    or not math.isfinite(ask)
                    or not 0 < bid <= ask
                ):
                    raise ValueError(f"Invalid XAUUSDm tick in {path.name}")
                bucket = stamp[:16]
                mid = (bid + ask) / 2
                if bucket != previous[:16]:
                    minute = int(
                        datetime.fromisoformat(bucket).replace(tzinfo=UTC).timestamp() // 60
                    )
                    minutes[minute] = [mid, mid, bid, ask]
                bar = minutes[minute]
                bar[:] = [max(bar[0], mid), min(bar[1], mid), bid, ask]
                previous = stamp
    return minutes


def samples(minutes: dict[int, list[float]]) -> tuple[np.ndarray, ...]:
    times = np.array(sorted(minutes))
    bars = np.array([minutes[t] for t in times])
    inputs, outcomes, timestamps = [], [], []
    for segment in np.split(np.arange(len(times)), np.flatnonzero(np.diff(times) != 1) + 1):
        if len(segment) <= LOOKBACK + HORIZON + 1:
            continue
        highs, lows, bids, asks = bars[segment].T
        mid = (bids + asks) / 2
        changes = np.diff(np.log(mid))
        features = np.column_stack(
            (changes, (highs[1:] - lows[1:]) / mid[1:], (asks[1:] - bids[1:]) / mid[1:])
        )
        for i in range(LOOKBACK, len(segment) - HORIZON - 1):
            entry, exit_ = i + 1, i + 1 + HORIZON
            inputs.append(features[i - LOOKBACK : i].ravel())
            outcomes.append((bids[entry] - asks[exit_], bids[exit_] - asks[entry]))
            timestamps.append(times[segment[i]])
    sells, buys = np.array(outcomes).T
    labels = np.where(buys > 0, 1, np.where(sells > 0, -1, 0))
    return np.array(inputs), labels, np.array(timestamps), sells, buys


def measure(probabilities: np.ndarray, sample: tuple[np.ndarray, ...]) -> dict:
    _, labels, timestamps, sells, buys = sample
    decisions = CLASSES[probabilities.argmax(axis=1)]
    next_allowed = -1
    pnl = []
    for t, action, sell, buy in zip(timestamps, decisions, sells, buys, strict=True):
        if action and t >= next_allowed:
            pnl.append(buy if action == 1 else sell)
            next_allowed = t + 1 + HORIZON
    return {
        "accuracy": round(float(accuracy_score(labels, decisions)), 4),
        "macroF1": round(
            float(f1_score(labels, decisions, labels=CLASSES, average="macro", zero_division=0)), 4
        ),
        "logLoss": round(float(log_loss(labels, probabilities, labels=CLASSES)), 4),
        "trades": len(pnl),
        "netPerTrade": round(float(np.mean(pnl)), 4) if pnl else None,
    }


def evaluate(path: Path) -> dict:
    windows = ["00:00", "07:00", "10:00", "13:00"]
    date = "2026-12-10"
    boundaries = [
        int(datetime.fromisoformat(f"{date}T{time}+00:00").timestamp() // 60) for time in windows
    ]
    minutes = read_minutes(path)
    if not minutes or min(minutes) > boundaries[0] + 1 or max(minutes) < boundaries[-1] - 1:
        raise ValueError("Expected the Exness archive for 2026-12-10 through 13:00 UTC")
    train, validation, holdout = (
        samples({t: bar for t, bar in minutes.items() if start <= t < end})
        for start, end in zip(boundaries[:-1], boundaries[1:], strict=True)
    )

    scaler = StandardScaler().fit(train[0])
    x_train, x_validation, x_holdout = map(scaler.transform, (train[0], validation[0], holdout[0]))
    linear = LogisticRegression(max_iter=500).fit(x_train, train[1])
    network = MLPClassifier(
        hidden_layer_sizes=(64, 32, 16), alpha=0.01, batch_size=128, shuffle=False, random_state=17
    )
    best_model = None
    best_loss = np.inf
    selected_epoch = 0
    for epoch in range(1, 31):
        network.partial_fit(x_train, train[1], classes=CLASSES)
        loss = log_loss(validation[1], network.predict_proba(x_validation), labels=CLASSES)
        if loss < best_loss:
            best_model, best_loss, selected_epoch = deepcopy(network), loss, epoch
        if epoch - selected_epoch >= 5:
            break
    if best_model is None:
        raise RuntimeError("Training did not produce a valid model")

    prior = (np.bincount(train[1] + 1, minlength=3) + 1) / (len(train[1]) + len(CLASSES))
    majority = np.broadcast_to(prior, (len(holdout[1]), len(CLASSES)))
    linear_probabilities = majority.copy()
    seen = np.searchsorted(CLASSES, linear.classes_)
    linear_probabilities[:, seen] = linear.predict_proba(x_holdout) * prior[seen].sum()
    return {
        "source": "Exness Tick History · XAUUSDm",
        "lookbackMinutes": LOOKBACK,
        "horizonMinutes": HORIZON,
        "date": date,
        "trainingWindowUtc": windows[:2],
        "validationWindowUtc": windows[1:3],
        "holdoutWindowUtc": windows[2:],
        "trainingSamples": len(train[1]),
        "validationSamples": len(validation[1]),
        "holdoutSamples": len(holdout[1]),
        "holdoutClassCounts": dict(
            zip(
                ("sell", "wait", "buy"),
                np.bincount(holdout[1] + 1, minlength=3).tolist(),
                strict=True,
            )
        ),
        "selectedEpoch": selected_epoch,
        "metrics": {
            "mlp": measure(best_model.predict_proba(x_holdout), holdout),
            "logistic": measure(linear_probabilities, holdout),
            "majority": measure(majority, holdout),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(evaluate(args.archive), indent=2) + "\n", encoding="utf-8")
