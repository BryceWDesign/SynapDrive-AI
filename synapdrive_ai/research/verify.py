"""Verify a campaign's recorded predictions, split identities and reported counts."""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

from synapdrive_ai.neuro.signal_quality import SignalQualityAnalyzer
from synapdrive_ai.research.campaign import load, selective
from synapdrive_ai.research.learning import CLASSES, scores


def verify(report: dict, path: Path) -> None:
    if report["dataset_sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError("dataset hash mismatch")
    x, y, subject, run, trials, identity = load(path)
    quality = SignalQualityAnalyzer(identity.sampling_rate)
    lookup = dict(zip(trials, y))
    expected = set(subject)
    seen: set[str] = set()
    totals = dict.fromkeys(("injected", "full_excluded", "research_eligible", "correct"), 0)
    for row in report["participants"]:
        p = row["subject"]
        if p in seen or p not in expected:
            raise ValueError("participant coverage mismatch")
        seen.add(p)
        audit = np.flatnonzero((subject == p) & (run == 12))
        ids = trials[audit].tolist()
        reports = [quality.analyze(x[i]) for i in audit]
        usable = [r.score >= 0.8 and not r.excluded_channels for r in reports]
        if row["quality_usable"] != usable:
            raise ValueError("quality evidence mismatch")
        if row["audit_trials"] != ids or row["truth"] != [lookup[i] for i in ids]:
            raise ValueError("audit identity mismatch")
        truth = np.asarray(row["truth"])
        for name in ("csp_full", "full_label_search"):
            key = "csp_probabilities" if name == "csp_full" else name + "_probabilities"
            check_metrics(row[name], row[key], truth)
        pool = set(trials[(subject == p) & (run == 4)])
        middle = trials[(subject == p) & (run == 8)]
        v, c = (a.tolist() for a in np.array_split(middle, 2))
        for arm in row["arms"].values():
            q = arm["queries"]
            if (len(q) != report["budget"] or len(set(q)) != len(q) or not set(q) <= pool
                    or arm["observed_labels"] != [lookup[i] for i in q]
                    or arm["selection_trials"] != v or arm["calibration_trials"] != c):
                raise ValueError("development evidence mismatch")
            for metric in ("frozen", "fixed_logcov", "prequential", "shadow_repair"):
                key = ("shadow_probabilities" if metric == "shadow_repair"
                       else metric + "_probabilities")
                check_metrics(arm[metric], arm[key], truth)
            if arm["selective"] != selective(np.asarray(arm["frozen_probabilities"]), truth,
                                             np.asarray(row["quality_usable"], dtype=bool)):
                raise ValueError("selective counts mismatch")
            previous = set(q)
            flattened = []
            for event in arm["shadow_events"]:
                batch = event["batch"]
                flattened.extend(batch)
                if "shadow_fit_trials" in event:
                    used = set(event["shadow_fit_trials"])
                    if not used <= previous or used & set(batch):
                        raise ValueError("shadow evaluation overlaps future/current evidence")
                previous.update(batch)
            if flattened != ids:
                raise ValueError("nonchronological shadow stream")
        if sorted(f["missing_channel_index"] for f in row["channel_faults"]) != list(
            range(len(identity.channels))
        ):
            raise ValueError("incomplete channel fault coverage")
        for fault in row["channel_faults"]:
            missing = fault["missing_channel_index"]
            keep = [i for i in range(len(identity.channels)) if i != missing]
            expected_offsets = []
            full_excluded = 0
            for offset, i in enumerate(audit):
                damaged = x[i].copy()
                damaged[missing] = 0
                full = quality.analyze(damaged)
                reduced = quality.analyze(damaged[keep])
                full_excluded += int(bool(full.excluded_channels))
                if (usable[offset] and full.excluded_channels == (missing,)
                        and not reduced.excluded_channels and reduced.score >= 0.8):
                    expected_offsets.append(offset)
            if (fault["eligible_offsets"] != expected_offsets
                    or fault["full_excluded"] != full_excluded):
                raise ValueError("channel fault eligibility mismatch")
            offsets = fault["eligible_offsets"]
            predictions = np.asarray(fault["predictions"])
            if (len(set(offsets)) != len(offsets) or any(i < 0 or i >= len(ids) for i in offsets)
                    or fault["injected"] != len(ids) or fault["research_eligible"] != len(offsets)
                    or len(predictions) != len(offsets)
                    or not set(predictions) <= set(CLASSES)
                    or fault["correct"] != int(np.sum(predictions == truth[offsets]))):
                raise ValueError("fault counts mismatch")
            for k in totals:
                totals[k] += fault[k]
    if seen != expected or totals != report["channel_fault_totals"]:
        raise ValueError("incomplete evidence")
    for metric, value in report["aggregate_balanced_accuracy"].items():
        if metric in {"csp_full", "full_label_search"}:
            observed = [r[metric]["balanced_accuracy"] for r in report["participants"]]
        else:
            arm, name = metric.split("_", 1)
            observed = [r["arms"][arm][name]["balanced_accuracy"] for r in report["participants"]]
        if not np.isclose(value, np.mean(observed), rtol=0, atol=1e-12):
            raise ValueError("aggregate mismatch")


def check_metrics(reported: dict, values: list, y: np.ndarray) -> None:
    p = np.asarray(values)
    if (p.shape != (len(y), len(CLASSES)) or not np.isfinite(p).all()
            or np.any(p < 0) or np.any(p > 1) or not np.allclose(p.sum(axis=1), 1)):
        raise ValueError("invalid probability evidence")
    computed = scores(p, y)
    if set(computed) != set(reported) or any(
        not np.isclose(computed[k], reported[k], rtol=0, atol=1e-12) for k in computed
    ):
        raise ValueError("prediction metric mismatch")
