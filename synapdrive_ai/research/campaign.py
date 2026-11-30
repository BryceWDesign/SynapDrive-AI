"""Retrospective, chronological EEG experiments; never a runtime qualification."""
from __future__ import annotations

import hashlib
import json
import platform
from pathlib import Path

import numpy as np

from synapdrive_ai.decoding import AcquisitionIdentity, EEGDecoder
from synapdrive_ai.neuro.signal_quality import SignalQualityAnalyzer
from synapdrive_ai.research.channel_faults import investigate
from synapdrive_ai.research.learning import (
    CLASSES,
    choose_query,
    features,
    personalized,
    scores,
    select,
)
from synapdrive_ai.research.revision import fingerprint, shadow_repair

BUDGET = 12
SEED = 2311


def load(path: Path):
    with np.load(path, allow_pickle=False) as d:
        x, y, subject, run, trial = (d[k] for k in ("X", "y", "subject", "run", "trial"))
        metadata = json.loads(str(d["identity"]))
    metadata["channels"] = tuple(metadata["channels"])
    identity = AcquisitionIdentity(**metadata)
    if (x.ndim != 3 or x.shape[1:] != (len(identity.channels), identity.samples)
            or any(v.ndim != 1 or len(v) != len(x) for v in (y, subject, run, trial))
            or not np.isfinite(x).all() or set(y) != set(CLASSES)
            or set(run) != {4, 8, 12} or len(set(trial)) != len(x)
            or len(set(EEGDecoder._hashes(x))) != len(x) or len(np.unique(subject)) < 2):
        raise ValueError("invalid, duplicated or unsupported dataset")
    # Order by numeric annotation index, not lexical ordering (event10 vs event2).
    order = sorted(
        range(len(x)), key=lambda i: (subject[i], run[i], int(trial[i].split("event")[-1]))
    )
    for i in order:
        if not trial[i].startswith(f"{subject[i]}/R{run[i]:02d}/event"):
            raise ValueError("trial identity does not match participant and run")
    return x[order], y[order], subject[order], run[order], trial[order], identity


def acquire(bank, prior, prior_y, pool, reveal, strategy, budget, seed):
    """The learner only receives pool labels through the explicit reveal callback."""
    if (strategy not in {"active", "random"} or not 0 < budget <= len(pool)
            or len(set(pool)) != len(pool) or set(pool) & set(prior)):
        raise ValueError("invalid query policy or budget")
    rng = np.random.default_rng(seed)
    selected: list[int] = []
    observed: list[str] = []
    for _ in range(budget):
        s = np.asarray(selected, dtype=int)
        models = personalized(bank, prior, prior_y, s, np.asarray(observed, dtype=str))
        remaining = np.setdiff1d(pool, s)
        q = (choose_query(bank, models, remaining, s) if strategy == "active"
             else int(rng.choice(remaining)))
        label = str(reveal(q))
        if label not in CLASSES:
            raise ValueError("unknown label")
        selected.append(q)
        observed.append(label)
    return np.asarray(selected), np.asarray(observed)


def selective(prob: np.ndarray, y: np.ndarray, usable: np.ndarray) -> list[dict]:
    """Offline command-error counts, never permits or estimates of false alarms/hour."""
    predicted = CLASSES[prob.argmax(axis=1)]
    result = []
    for threshold in (0.5, 0.7, 0.9):
        admitted = usable & (predicted != "rest") & (prob.max(axis=1) >= threshold)
        result.append({"threshold": threshold, "epochs": len(y),
                       "accepted": int(admitted.sum()),
                       "correct": int(np.sum(admitted & (predicted == y))),
                       "wrong": int(np.sum(admitted & (predicted != y))),
                       "rest_false_positives": int(np.sum(admitted & (y == "rest")))})
    return result


def evaluate(path: Path, budget: int = BUDGET) -> dict:
    x, y, subject, run, trial, identity = load(path)
    bank = features(x, identity.sampling_rate)
    quality = SignalQualityAnalyzer(identity.sampling_rate)
    rows: list[dict] = []
    for p in np.unique(subject):
        prior = np.flatnonzero((subject != p) & (run == 4))
        pool, middle, audit = [np.flatnonzero((subject == p) & (run == r)) for r in (4, 8, 12)]
        if len(middle) < 8 or len(audit) < 6 or budget > len(pool):
            raise ValueError("insufficient observations for protocol")
        validation, calibration = np.array_split(middle, 2)
        # Baseline is the original full-label CSP approach, with identical test run.
        base = EEGDecoder(identity).train(x[pool], y[pool])
        base.calibrate(x[middle], y[middle])
        baseline = base.predict_proba(x[audit])
        row: dict = {"subject": str(p), "audit_trials": trial[audit].tolist(),
               "truth": y[audit].tolist(),
               "csp_full": scores(baseline, y[audit]), "csp_probabilities": baseline.tolist(),
               "quality_excluded": sum(
                   bool(quality.analyze(x[i]).excluded_channels) for i in audit
               ),
               "arms": {},
               "channel_faults": investigate(x, y, identity.sampling_rate, prior, pool,
                                             validation, calibration, audit)}
        # A same-person-label-budget challenger against the original full CSP.
        all_models = personalized(bank, prior, y[prior], pool, y[pool])
        all_policy = select(
            all_models, bank, validation, y[validation], calibration, y[calibration]
        )
        all_prob = all_models[all_policy.family].predict(
            bank[all_policy.family][audit], all_policy.temperature
        )
        row["full_label_search"] = scores(all_prob, y[audit])
        row["full_label_search_probabilities"] = all_prob.tolist()
        row["full_label_family"] = all_policy.family
        usable = np.asarray([quality.analyze(x[i]).score >= 0.8
                             and not quality.analyze(x[i]).excluded_channels for i in audit])
        row["quality_usable"] = usable.tolist()
        for strategy in ("active", "random"):
            def reveal(i):
                if i not in pool:
                    raise ValueError("query outside training pool")
                return y[i]

            chosen, observed = acquire(bank, prior, y[prior], pool, reveal, strategy, budget, SEED)
            models = personalized(bank, prior, y[prior], chosen, observed)
            policy = select(models, bank, validation, y[validation], calibration, y[calibration])
            f, temp = policy.family, policy.temperature
            frozen = models[f].predict(bank[f][audit], temp)
            # A separate test-then-train experiment: every prediction precedes its label.
            # Labels arrive in batches of five, including the last partial batch only if used.
            online: list[np.ndarray] = []
            updates: list[dict] = []
            recent: list[int] = []
            history: list[int] = []
            current = models[f]
            for offset, i in enumerate(audit):
                prob = current.predict(bank[f][i:i + 1], temp)[0]
                online.append(prob)
                recent.append(int(i))
                if len(recent) == 5 and offset + 1 < len(audit):
                    history.extend(recent)
                    # Fixed window: keep original discovery labels and at most 15 new labels.
                    extra = np.asarray(history[-15:])
                    ids = np.concatenate([chosen, extra])
                    current = personalized({f: bank[f]}, prior, y[prior], ids,
                                           np.concatenate([observed, y[extra]]))[f]
                    updates.append({"after_trial": str(trial[i]),
                                    "new_labels": trial[recent].tolist(),
                                    "retained_labels": trial[ids].tolist()})
                    recent = []
            # A fixed conventional decoder family under the same acquired labels.
            fixed = models["logcov"].predict(bank["logcov"][audit])
            shadow, shadow_events = shadow_repair(
                bank[f], f, models[f], temp, prior, y[prior], chosen, observed, audit,
                lambda i: str(y[i]),
            )
            for event in shadow_events:
                event["batch"] = trial[event["batch"]].tolist()
                if "shadow_fit_indices" in event:
                    event["shadow_fit_trials"] = trial[event.pop("shadow_fit_indices")].tolist()
            row["arms"][strategy] = {
                "queries": trial[chosen].tolist(), "observed_labels": observed.tolist(),
                "prior_labels": len(prior), "personal_labels_before_audit": budget + len(middle),
                "selection_trials": trial[validation].tolist(),
                "calibration_trials": trial[calibration].tolist(),
                "family": f, "temperature": temp, "candidate_validation": policy.candidates,
                "model_fingerprint": fingerprint(models[f]),
                "shadow_repair": scores(shadow, y[audit]),
                "shadow_probabilities": shadow.tolist(), "shadow_events": shadow_events,
                "frozen": scores(frozen, y[audit]), "frozen_probabilities": frozen.tolist(),
                "selective": selective(frozen, y[audit], usable),
                "fixed_logcov": scores(fixed, y[audit]),
                "fixed_logcov_probabilities": fixed.tolist(),
                "prequential": scores(np.asarray(online), y[audit]),
                "prequential_probabilities": np.asarray(online).tolist(), "updates": updates,
            }
        rows.append(row)
    aggregate = {"csp_full": float(np.mean([r["csp_full"]["balanced_accuracy"] for r in rows]))}
    aggregate["full_label_search"] = float(np.mean([
        r["full_label_search"]["balanced_accuracy"] for r in rows
    ]))
    for arm in ("active", "random"):
        for metric in ("frozen", "fixed_logcov", "prequential", "shadow_repair"):
            aggregate[f"{arm}_{metric}"] = float(np.mean([
                r["arms"][arm][metric]["balanced_accuracy"] for r in rows]))
    delta = np.asarray([r["arms"]["active"]["frozen"]["balanced_accuracy"]
                        - r["arms"]["random"]["frozen"]["balanced_accuracy"] for r in rows])
    draws = np.random.default_rng(SEED).choice(delta, (5000, len(delta)), replace=True).mean(1)
    return {"schema": "synapdrive.offline-research.v3",
            "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "python": platform.python_version(), "numpy": np.__version__,
            "scope": "retrospective reused EEGMMIDB subset; no execution or clinical evidence",
            "channel_fault_totals": {k: sum(f[k] for r in rows for f in r["channel_faults"])
                                     for k in ("injected", "full_excluded", "research_eligible",
                                               "correct")},
            "budget": budget, "seed": SEED, "aggregate_balanced_accuracy": aggregate,
            "active_minus_random_paired_bootstrap_95": np.quantile(draws, [0.025, 0.975]).tolist(),
            "participants": rows}
