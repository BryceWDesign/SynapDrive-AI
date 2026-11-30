"""Delayed, label-supervised shadow evaluation; not operational model admission."""
from __future__ import annotations

import hashlib
from collections.abc import Callable

import numpy as np

from synapdrive_ai.research.learning import Model, loss, personalized


def fingerprint(model: Model) -> str:
    digest = hashlib.sha256()
    for value in (model.mean, model.scale, model.coef, model.intercept):
        a = np.asarray(value, dtype="<f8")
        digest.update(str(a.shape).encode())
        digest.update(a.tobytes())
    return digest.hexdigest()


def shadow_repair(bank: np.ndarray, family: str, initial: Model, temperature: float,
                  prior: np.ndarray, prior_y: np.ndarray, chosen: np.ndarray,
                  observed: np.ndarray, stream: np.ndarray,
                  reveal: Callable[[int], str], batch_size: int = 5):
    """Predict, reveal, then propose or compare a disjoint, delayed shadow candidate.

    No pseudo-labels. A candidate trained on batch A is scored on batch B before
    promotion. The frozen branch is retained; a separate experiment reports whether
    these small-sample decisions help. Thresholds are research heuristics only.
    """
    if batch_size < 2 or len(set(stream)) != len(stream):
        raise ValueError("invalid stream")
    if set(stream) & (set(prior) | set(chosen)):
        raise ValueError("stream overlaps fitted observations")
    current = initial
    pending: Model | None = None
    pending_train: list[int] = []
    history: list[int] = []
    labels: list[str] = []
    pred: list[np.ndarray] = []
    events: list[dict] = []
    for start in range(0, len(stream), batch_size):
        batch = stream[start:start + batch_size]
        active_prob = current.predict(bank[batch], temperature)
        shadow_prob = pending.predict(bank[batch], temperature) if pending is not None else None
        pred.extend(active_prob)
        # No label access before both predictions are materialized.
        truth = np.asarray([reveal(int(i)) for i in batch])
        active_loss = loss(active_prob, truth)
        event: dict = {"batch": batch.tolist(), "active": fingerprint(current),
                       "active_loss": active_loss, "decision": "retain"}
        if pending is not None and shadow_prob is not None:
            shadow_loss = loss(shadow_prob, truth)
            event.update({"shadow": fingerprint(pending), "shadow_loss": shadow_loss,
                          "shadow_fit_indices": pending_train.copy()})
            if len(batch) == batch_size and shadow_loss + 0.05 < active_loss:
                current = pending
                event["decision"] = "research-promote"
            else:
                event["decision"] = "discard-shadow"
        pending = None
        history.extend(int(i) for i in batch)
        labels.extend(str(v) for v in truth)
        # Trigger only with observed high loss; no label-free claim of concept drift.
        if active_loss > 1.0 and start + batch_size < len(stream):
            extra = np.asarray(history[-15:], dtype=int)
            yy = np.asarray(labels[-15:])
            ids = np.concatenate([chosen, extra])
            pending = personalized({family: bank}, prior, prior_y, ids,
                                   np.concatenate([observed, yy]))[family]
            pending_train = ids.tolist()
            event["proposed"] = fingerprint(pending)
        events.append(event)
    return np.asarray(pred), events
