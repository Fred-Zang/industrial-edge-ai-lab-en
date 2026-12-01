"""Lightweight local ML: synthetic sensor inputs, SHA-256 JSON model and metrics.

CLI: python -m industrial_edge_lab.ml.model train data/ml/model.json
CLI: python -m industrial_edge_lab.ml.model predict data/ml/model.json 88 3.1
Dependencies: standard library. No code deserialization (pickle prohibited).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import sys
from pathlib import Path

FEATURES = ["temperature_c", "vibration_mm_s"]


def samples(seed: int = 205, count: int = 300) -> list[dict]:
    """Generate a fixed-seed dataset labeled by a simulation oracle."""
    generator = random.Random(seed)
    rows = []
    for index in range(count):
        temperature = round(generator.uniform(35, 105), 2)
        vibration = round(generator.uniform(0.2, 6.3), 2)
        # The simulated industrial oracle supplies ground-truth labels for evaluation.
        anomaly = temperature > 80 or vibration > 4
        rows.append(
            {
                "id": index,
                "temperature_c": temperature,
                "vibration_mm_s": vibration,
                "label": int(anomaly),
            }
        )
    return rows


def split(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split by stable ID to prevent overlap between training and test sets."""
    return [r for r in rows if r["id"] % 5], [r for r in rows if r["id"] % 5 == 0]


def infer(model: dict, temperature_c: float, vibration_mm_s: float) -> dict:
    """Apply a serialized model after checking that inputs are finite numbers."""
    if not all(
        isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
        for value in (temperature_c, vibration_mm_s)
    ):
        raise ValueError("Non-numeric or non-finite sensor values")
    validate(model)
    alert = temperature_c > model["temperature_cut"] or vibration_mm_s > model["vibration_cut"]
    return {
        "anomaly": bool(alert),
        "model_version": model["version"],
        "features": {"temperature_c": temperature_c, "vibration_mm_s": vibration_mm_s},
    }


def validate(model: dict) -> None:
    """Reject unexpected schema, types, versions and features."""
    if not isinstance(model, dict) or model.get("schema") != 1:
        raise ValueError("Invalid model schema")
    if model.get("features") != FEATURES or not isinstance(model.get("version"), str):
        raise ValueError("Invalid features or version")
    for key in ("temperature_cut", "vibration_cut"):
        value = model.get(key)
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
        ):
            raise ValueError(f"Invalid coefficient: {key}")


def score(model: dict, rows: list[dict]) -> dict:
    """Measure precision and recall using TP, TN, FP and FN counts."""
    tp = tn = fp = fn = 0
    for r in rows:
        p = int(infer(model, r["temperature_c"], r["vibration_mm_s"])["anomaly"])
        y = r["label"]
        tp += p == 1 and y == 1
        tn += p == 0 and y == 0
        fp += p == 1 and y == 0
        fn += p == 0 and y == 1
    return {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
    }


def train(rows: list[dict], version: str = "ml-v0.5.0") -> tuple[dict, dict]:
    """Learn two thresholds by grid search without inspecting the test set."""
    candidates = []
    for temp in range(70, 91, 2):
        for vibration_tenths in range(30, 53, 2):
            model = {
                "schema": 1,
                "version": version,
                "features": FEATURES,
                "temperature_cut": float(temp),
                "vibration_cut": vibration_tenths / 10,
            }
            metrics = score(model, rows)
            denominator = metrics["precision"] + metrics["recall"]
            f1 = 2 * metrics["precision"] * metrics["recall"] / denominator if denominator else 0.0
            candidates.append((f1, -metrics["fp"], -metrics["fn"], model))
    best = max(candidates, key=lambda entry: entry[:3])[3]
    return best, score(best, rows)


def save(path: str | Path, model: dict, metrics: dict) -> dict:
    """Atomically write a JSON envelope containing the model SHA-256 digest."""
    validate(model)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    canonical = json.dumps(model, sort_keys=True, separators=(",", ":")).encode()
    envelope = {
        "model": model,
        "sha256": hashlib.sha256(canonical).hexdigest(),
        "metrics": metrics,
        "format": "safe-json-v1",
    }
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(envelope, indent=2, sort_keys=True), encoding="utf-8")
    temporary.replace(target)
    return envelope


def load(path: str | Path) -> dict:
    """Verify the digest before returning the model (no executable code)."""
    envelope = json.loads(Path(path).read_text(encoding="utf-8"))
    if envelope.get("format") != "safe-json-v1":
        raise ValueError("Unknown file format")
    model = envelope["model"]
    validate(model)
    canonical = json.dumps(model, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(canonical).hexdigest() != envelope.get("sha256"):
        raise ValueError("Invalid model digest")
    return model


def predict_or_fallback(path: str | Path, temp: float, vib: float) -> dict:
    """Fall back to P01 rules if no validated model is available."""
    try:
        return infer(load(path), temp, vib)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        if not all(
            isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
            for x in (temp, vib)
        ):
            raise ValueError("Invalid sensor value") from None
        return {
            "anomaly": temp > 80 or vib > 4,
            "model_version": "fallback-rules-p01",
            "features": {"temperature_c": temp, "vibration_mm_s": vib},
        }


def main(argv: list[str]) -> int:
    """CLI entry point returning an exit code to the parent shell."""
    if len(argv) >= 3 and argv[1] == "train":
        training, testing = split(samples())
        model, _ = train(training)
        print(json.dumps(save(argv[2], model, score(model, testing)), indent=2))
        return 0
    if len(argv) == 5 and argv[1] == "predict":
        print(json.dumps(predict_or_fallback(argv[2], float(argv[3]), float(argv[4]))))
        return 0
    print("Usage: train PATH | predict PATH TEMPERATURE VIBRATION")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
