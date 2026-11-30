from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pytest

from synapdrive_ai.research.campaign import acquire, evaluate, load, selective
from synapdrive_ai.research.learning import CLASSES, features, personalized, scores, select
from synapdrive_ai.research.revision import fingerprint, shadow_repair
from synapdrive_ai.research.verify import check_metrics, verify

ASSET = Path(__file__).parents[1] / "assets/recorded_eeg.npz"


@pytest.fixture(scope="module")
def data():
    return load(ASSET)


@pytest.fixture(scope="module")
def report():
    return evaluate(ASSET)


def test_features_are_epoch_local(data):
    x, _, _, _, _, identity = data
    a = features(x[:5], identity.sampling_rate)
    b = features(x[:1], identity.sampling_rate)
    for k in a:
        assert np.allclose(a[k][0], b[k][0], atol=1e-10)
        assert np.isfinite(a[k]).all()
    assert a["power"].shape[1] == 27
    assert a["logcov"].shape[1] == 135
    assert a["joint"].shape[1] == 162


@pytest.mark.parametrize("bad", [np.zeros((2, 1, 480)), np.zeros((2, 9, 10)),
                                 np.full((2, 9, 480), np.nan)])
def test_invalid_epoch_shape_or_values(bad):
    with pytest.raises(ValueError):
        features(bad, 160)


def test_acquisition_requires_a_real_reveal(data):
    x, y, subject, run, _, identity = data
    prior = np.flatnonzero((subject != "S001") & (run == 4))
    pool = np.flatnonzero((subject == "S001") & (run == 4))
    bank = features(x, identity.sampling_rate)
    seen = []

    def reveal(i):
        assert i in pool and i not in seen
        seen.append(i)
        return y[i]

    chosen, labels = acquire(bank, prior, y[prior], pool, reveal, "active", 4, 123)
    assert chosen.tolist() == seen
    assert np.array_equal(labels, y[chosen])
    again, _ = acquire(bank, prior, y[prior], pool, lambda i: y[i], "active", 4, 123)
    assert np.array_equal(chosen, again)
    with pytest.raises(ValueError):
        acquire(bank, prior, y[prior], pool, reveal, "active", len(pool) + 1, 1)


def test_audit_signal_changes_do_not_change_development_model(data):
    x, y, subject, run, _, identity = data
    prior = np.flatnonzero((subject != "S001") & (run == 4))
    pool = np.flatnonzero((subject == "S001") & (run == 4))
    middle = np.flatnonzero((subject == "S001") & (run == 8))
    validation, calibration = np.array_split(middle, 2)
    bank = features(x, identity.sampling_rate)
    altered = x.copy()
    altered[run == 12] *= 1000
    changed = features(altered, identity.sampling_rate)
    identities = []
    for b in (bank, changed):
        q, labels = acquire(b, prior, y[prior], pool, lambda i: y[i], "active", 4, 5)
        models = personalized(b, prior, y[prior], q, labels)
        policy = select(models, b, validation, y[validation], calibration, y[calibration])
        identities.append((q.tolist(), policy.family, policy.temperature,
                           fingerprint(models[policy.family])))
    assert identities[0] == identities[1]


def test_shadow_first_batch_cannot_use_its_labels(data):
    x, y, subject, run, _, identity = data
    bank = features(x, identity.sampling_rate)
    prior = np.flatnonzero((subject != "S001") & (run == 4))
    pool = np.flatnonzero((subject == "S001") & (run == 4))[:12]
    stream = np.flatnonzero((subject == "S001") & (run == 12))
    initial = personalized(bank, prior, y[prior], pool, y[pool])["power"]
    a, events = shadow_repair(bank["power"], "power", initial, 1, prior, y[prior],
                              pool, y[pool], stream, lambda i: str(y[i]))
    b, _ = shadow_repair(bank["power"], "power", initial, 1, prior, y[prior],
                         pool, y[pool], stream, lambda i: str(CLASSES[0]))
    assert np.array_equal(a[:5], b[:5])
    past = set(pool)
    for event in events:
        if "shadow_fit_indices" in event:
            assert set(event["shadow_fit_indices"]) <= past
        past.update(event["batch"])
    with pytest.raises(ValueError, match="overlaps"):
        shadow_repair(bank["power"], "power", initial, 1, prior, y[prior],
                      pool, y[pool], pool, lambda i: str(y[i]))


def test_selective_quality_is_mandatory():
    p = np.array([[0.99, 0.005, 0.005], [0.99, 0.005, 0.005], [0.005, 0.99, 0.005]])
    y = np.array(["left", "rest", "rest"])
    a = selective(p, y, np.array([False, True, True]))
    assert all(r["accepted"] == 1 and r["wrong"] == 1
               and r["rest_false_positives"] == 1 for r in a)


def test_research_campaign_all_participants_and_budget(report):
    verify(report, ASSET)
    assert len(report["participants"]) == 8
    assert sum(len(r["audit_trials"]) for r in report["participants"]) == 240
    for r in report["participants"]:
        for arm in r["arms"].values():
            assert len(arm["queries"]) == 12
            assert arm["personal_labels_before_audit"] == 42
            assert len(arm["updates"]) == 5
            assert len(set(arm["queries"])) == 12
    faults = report["channel_fault_totals"]
    assert faults["injected"] == faults["full_excluded"] == 2160
    assert 0 < faults["research_eligible"] <= faults["injected"]
    assert faults["correct"] <= faults["research_eligible"]


@pytest.mark.parametrize("tamper", ["label", "metric", "query", "future", "hash", "fault"])
def test_report_verifier_rejects_tampering(report, tamper):
    modified = copy.deepcopy(report)
    row = modified["participants"][0]
    arm = row["arms"]["active"]
    if tamper == "label":
        row["truth"][0] = "invalid"
    elif tamper == "metric":
        arm["frozen"]["accuracy"] = -1
    elif tamper == "query":
        arm["queries"][0] = row["audit_trials"][0]
    elif tamper == "future":
        arm["shadow_events"][0]["shadow_fit_trials"] = [row["audit_trials"][-1]]
    elif tamper == "hash":
        modified["dataset_sha256"] = "0" * 64
    elif tamper == "fault":
        row["channel_faults"][0]["correct"] = -1
    with pytest.raises(ValueError):
        verify(modified, ASSET)


def test_probability_verification():
    p = np.array([[0.8, 0.1, 0.1], [0.1, 0.8, 0.1], [0.1, 0.1, 0.8]])
    y = CLASSES.copy()
    check_metrics(scores(p, y), p.tolist(), y)
    with pytest.raises(ValueError):
        check_metrics(scores(p, y), (p * 2).tolist(), y)


def test_duplicate_dataset_rejected(tmp_path):
    with np.load(ASSET, allow_pickle=False) as d:
        fields = {k: d[k] for k in d.files}
    fields["X"][1] = fields["X"][0]
    path = tmp_path / "duplicate.npz"
    np.savez(path, **fields)
    with pytest.raises(ValueError, match="duplicated"):
        load(path)


def test_shipped_report_verifies():
    path = ASSET.parents[2] / "results/v3-recorded-eeg.json"
    if path.exists():
        verify(json.loads(path.read_text(encoding="utf-8")), ASSET)
