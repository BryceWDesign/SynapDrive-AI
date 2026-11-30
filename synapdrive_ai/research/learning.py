"""Bounded probabilistic representation search and supervised active learning.

All candidates are research-only. There is deliberately no intent-packet API.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

CLASSES = np.array(["left", "rest", "right"])
BANDS = ((8, 13), (13, 30), (8, 30))
FAMILIES = ("power", "logcov", "joint")


def features(x: np.ndarray, rate: float) -> dict[str, np.ndarray]:
    """Per-epoch transforms; no cross-epoch fitted statistics or future labels."""
    from scipy.signal import butter, sosfiltfilt

    x = np.asarray(x, dtype=float)
    if (x.ndim != 3 or x.shape[1] < 2 or x.shape[2] < 64
            or not np.isfinite(x).all() or not 60 < rate <= 2000):
        raise ValueError("invalid research epochs")
    x = x - x.mean(axis=1, keepdims=True)
    power, covariances = [], []
    c = x.shape[1]
    tri = np.triu_indices(c)
    for lo, hi in BANDS:
        sos = butter(4, [lo, hi], btype="bandpass", fs=rate, output="sos")
        z = sosfiltfilt(sos, x, axis=-1)
        cov = z @ z.transpose(0, 2, 1) / z.shape[-1]
        diag = np.diagonal(cov, axis1=1, axis2=2)
        power.append(np.log(np.maximum(diag, 1e-24)))
        # Log-Euclidean SPD features with fixed trace normalization and shrinkage.
        trace = np.maximum(np.trace(cov, axis1=1, axis2=2), 1e-24)
        norm = cov / trace[:, None, None]
        vals, vecs = np.linalg.eigh(0.95 * norm + 0.05 * np.eye(c) / c)
        logcov = (vecs * np.log(np.maximum(vals, 1e-12))[:, None, :]) @ vecs.transpose(0, 2, 1)
        covariances.append(logcov[:, tri[0], tri[1]])
    p = np.concatenate(power, axis=1)
    q = np.concatenate(covariances, axis=1)
    return {"power": p, "logcov": q, "joint": np.concatenate([p, q], axis=1)}


def loss(p: np.ndarray, y: np.ndarray) -> float:
    if len(y) == 0 or p.shape != (len(y), len(CLASSES)) or not np.isin(y, CLASSES).all():
        raise ValueError("invalid labeled probability evidence")
    indices = np.searchsorted(CLASSES, y)
    return float(-np.log(np.clip(p[np.arange(len(y)), indices], 1e-12, 1)).mean())


def scores(p: np.ndarray, y: np.ndarray) -> dict[str, float | int]:
    pred = CLASSES[p.argmax(axis=1)]
    recalls = [float(np.mean(pred[y == c] == c)) for c in CLASSES if np.any(y == c)]
    return {"n": len(y), "accuracy": float(np.mean(pred == y)),
            "balanced_accuracy": float(np.mean(recalls)), "log_loss": loss(p, y),
            "brier": float(np.mean(np.sum((p - (y[:, None] == CLASSES)) ** 2, axis=1)))}


@dataclass(frozen=True)
class Model:
    mean: np.ndarray
    scale: np.ndarray
    coef: np.ndarray
    intercept: np.ndarray

    def predict(self, x: np.ndarray, temperature: float = 1.0) -> np.ndarray:
        z = ((x - self.mean) / self.scale) @ self.coef.T + self.intercept
        z = z / temperature
        z -= z.max(axis=1, keepdims=True)
        p = np.exp(z)
        return p / p.sum(axis=1, keepdims=True)


def fit(x: np.ndarray, y: np.ndarray, weights: np.ndarray) -> Model:
    from sklearn.linear_model import LogisticRegression

    if (x.ndim != 2 or len(x) != len(y) or len(weights) != len(y)
            or set(y) != set(CLASSES) or not np.isfinite(x).all()
            or not np.isfinite(weights).all() or np.any(weights <= 0)):
        raise ValueError("fit needs finite features and all classes")
    mean = np.average(x, axis=0, weights=weights)
    scale = np.maximum(np.sqrt(np.average((x - mean) ** 2, axis=0, weights=weights)), 1e-6)
    # Fixed L2 penalty; never optimized against the final run.
    lr = LogisticRegression(C=0.3, max_iter=500, solver="lbfgs")
    lr.fit((x - mean) / scale, y, sample_weight=weights)
    if not np.array_equal(lr.classes_, CLASSES):
        raise ValueError("class order mismatch")
    return Model(mean, scale, np.asarray(lr.coef_).copy(), np.asarray(lr.intercept_).copy())


def personalized(bank: dict[str, np.ndarray], prior: np.ndarray, prior_y: np.ndarray,
                 selected: np.ndarray, selected_y: np.ndarray) -> dict[str, Model]:
    if (not len(prior) or len(prior) != len(prior_y) or len(selected) != len(selected_y)
            or len(set(prior)) != len(prior) or len(set(selected)) != len(selected)
            or set(prior) & set(selected)):
        raise ValueError("invalid or overlapping development evidence")
    indices = np.concatenate([prior, selected])
    if np.any(indices < 0) or any(np.any(indices >= len(v)) for v in bank.values()):
        raise ValueError("development evidence outside feature bank")
    y = np.concatenate([prior_y, selected_y])
    # Population prior has the weight of nine personal labels, not 210.
    weights = np.concatenate([np.full(len(prior), 9.0 / len(prior)), np.ones(len(selected))])
    return {k: fit(v[indices], y, weights) for k, v in bank.items()}


def choose_query(bank: dict[str, np.ndarray], models: dict[str, Model],
                 remaining: np.ndarray, selected: np.ndarray) -> int:
    p = np.stack([models[k].predict(bank[k][remaining]) for k in FAMILIES])
    mean = p.mean(axis=0)
    entropy = -np.sum(mean * np.log(np.maximum(mean, 1e-12)), axis=1)
    disagreement = entropy + np.mean(np.sum(p * np.log(np.maximum(p, 1e-12)), axis=2), axis=0)
    if len(selected):
        m = models["power"]
        z = (bank["power"][remaining] - m.mean) / m.scale
        s = (bank["power"][selected] - m.mean) / m.scale
        distance = np.sqrt(np.mean((z[:, None, :] - s[None, :, :]) ** 2, axis=2)).min(axis=1)
        diversity = distance / (1 + distance)
    else:
        diversity = np.zeros(len(remaining))
    return int(remaining[np.argmax(entropy + disagreement + 0.25 * diversity)])


@dataclass(frozen=True)
class Selection:
    family: str
    temperature: float
    candidates: dict[str, dict[str, float | int]]


def select(models: dict[str, Model], bank: dict[str, np.ndarray], validation: np.ndarray,
           validation_y: np.ndarray, calibration: np.ndarray,
           calibration_y: np.ndarray) -> Selection:
    if (not len(validation) or not len(calibration) or set(validation) & set(calibration)):
        raise ValueError("selection and calibration must be disjoint")
    reports = {k: scores(m.predict(bank[k][validation]), validation_y) for k, m in models.items()}
    # Selection on earlier labeled observations, calibration on disjoint later observations.
    family = min(reports, key=lambda k: (reports[k]["log_loss"], k))
    m = models[family]
    t = min((0.5, 1.0, 2.0, 4.0, 8.0),
            key=lambda t: loss(m.predict(bank[family][calibration], t), calibration_y))
    return Selection(family, t, reports)
