"""Separate offline channel-loss experiments with prefit alternative representations."""
from __future__ import annotations

import numpy as np

from synapdrive_ai.neuro.signal_quality import SignalQualityAnalyzer
from synapdrive_ai.research.learning import CLASSES, features, personalized, select


def investigate(x, y, rate, prior, pool, validation, calibration, audit):
    """Fit each alternative before audit. Never alter the canonical quality gate.

    Fault injection uses real held-out epochs with one channel overwritten by zeros.
    A fallback is scored only when the full signal is excluded and the reduced signal
    passes the original quality heuristic. This does not qualify the alternative.
    """
    quality = SignalQualityAnalyzer(rate)
    clean = np.asarray([not quality.analyze(x[i]).excluded_channels
                        and quality.analyze(x[i]).score >= 0.8 for i in audit])
    results = []
    # Train only on earlier observations. Each channel hypothesis is fixed up front.
    development = np.concatenate([prior, pool, validation, calibration])
    n_prior, n_pool, n_val = len(prior), len(pool), len(validation)
    p = np.arange(n_prior)
    t = np.arange(n_prior, n_prior + n_pool)
    v = np.arange(n_prior + n_pool, n_prior + n_pool + n_val)
    c = np.arange(n_prior + n_pool + n_val, len(development))
    for missing in range(x.shape[1]):
        keep = np.asarray([i for i in range(x.shape[1]) if i != missing])
        bank = features(x[development][:, keep], rate)
        models = personalized(bank, p, y[prior], t, y[pool])
        policy = select(models, bank, v, y[validation], c, y[calibration])
        damaged = x[audit].copy()
        damaged[:, missing, :] = 0
        eligible = []
        for i, epoch in enumerate(damaged):
            full = quality.analyze(epoch)
            reduced = quality.analyze(epoch[keep])
            if (clean[i] and full.excluded_channels == (missing,)
                    and not reduced.excluded_channels and reduced.score >= 0.8):
                eligible.append(i)
        if eligible:
            test = features(damaged[eligible][:, keep], rate)
            prob = models[policy.family].predict(test[policy.family], policy.temperature)
            predictions = CLASSES[prob.argmax(axis=1)]
        else:
            predictions = np.asarray([], dtype=str)
        results.append({"missing_channel_index": missing, "family": policy.family,
                        "clean_original_epochs": int(clean.sum()), "injected": len(audit),
                        "full_excluded": sum(bool(quality.analyze(e).excluded_channels)
                                             for e in damaged),
                        "research_eligible": len(eligible),
                        "correct": int(np.sum(predictions == y[audit[eligible]])),
                        "eligible_offsets": eligible, "predictions": predictions.tolist()})
    return results
