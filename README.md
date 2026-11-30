# SynapDrive-AI 3.0.0

Neuroadaptive EEG research and governed assistive-access simulation. SynapDrive
studies how personalized neural decoders can acquire useful representations,
reduce supervised calibration demands and adapt to changing signal conditions
without granting experimental models execution authority.

Apache-2.0 software. Bundled recorded EEG has separate attribution terms in
[`DATA_LICENSE.txt`](synapdrive_ai/assets/DATA_LICENSE.txt).

## Research scope

The 3.0 release adds an offline adaptive-learning architecture to the existing
2.0 governed runtime. It uses recorded scalp EEG, not simulated physiological
success, to compare competing decoder representations and learning policies.

- Per-epoch filter-bank log-power and regularized log-Euclidean covariance
  representations, and their composition; candidate selection on separate
  earlier observations.
- Population priors excluding the target participant, personalized supervised
  updates, entropy/disagreement/diversity-based active label acquisition, and
  matched random-acquisition controls.
- Chronological test-then-train experiments, with bounded recent-memory updates
  and a separate delayed shadow-candidate comparison before research promotion.
- Offline single-channel fault localization and prefit alternative channel
  configurations, retaining the existing quality exclusions.
- Recorded probability evidence, trial identities, model fingerprints, selective
  error counts, participant-level metrics and a report verifier.
- Existing execution permits, acquisition identity, signal-quality gating,
  local access/privacy, consent, adaptation rollback, replay, and simulation
  safety checks remain in place. Experimental decoders have no action API and
  are not imported by the governed runtime.

## Run

Python 3.11–3.13. From a checkout on Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,eeg]"
python -m synapdrive_ai.v3 --out results/v3-reproduced.json
python -m synapdrive_ai.v3 --verify results/v3-recorded-eeg.json
python -m synapdrive_ai.v2 demo
python -m pytest -q
python -m scripts.validate_release --out validation.json
```

On Linux/macOS, use `python3 -m venv .venv` and `source .venv/bin/activate`.
For predictable research runtime set `OPENBLAS_NUM_THREADS=1` and
`OMP_NUM_THREADS=1` before running the campaign. The processed EEG subset is
included; installation needs dependency access, but the experiment is offline.
The `synapdrive-v2` entry point and fixed EEG experiment remain available.
The new installed entry point is `synapdrive-v3`.

## Recorded results

Retrospective evaluation of 240 R12 epochs from eight participants in the
bundled PhysioNet EEGMMIDB subset. R04 is used for training, R08 for development
selection/calibration. The earlier experiment already reported results on R12;
this is not a new locked external confirmation.

| Research arm | Mean balanced accuracy |
| --- | ---: |
| Original CSP-LDA (60 personal labels) | 49.52% |
| Full-label representation search (60 personal labels plus population prior) | 46.53% |
| Active acquisition, frozen (42 personal labels plus population prior) | 44.66% |
| Random acquisition, frozen (same label budget and prior) | 42.28% |
| Active acquisition, test-then-train | 46.37% |
| Active acquisition, delayed shadow revision | 45.85% |
| Random acquisition, test-then-train | 45.39% |
| Random acquisition, delayed shadow revision | 43.19% |

Active acquisition has a positive point estimate relative to random selection,
but the paired participant bootstrap interval includes zero. No new decoder
beats the full-label CSP baseline in this experiment. The results do not support
replacing the existing decoder or a reliable-access claim.

The single-channel fault campaign includes 2,160 repeated fault scenarios on
240 recorded epochs. The full quality check excludes all 2,160. Of 1,620
eligible reduced-channel research predictions, 873 are correct. No fallback is
operationally qualified. These are injected faults, not independent patients or
real hardware failure measurements.

See [results and limitations](RESULTS.md), the [protocol](docs/ADAPTIVE_RESEARCH.md)
and [complete report](results/v3-recorded-eeg.json) for details.

## Verification and boundaries

The governed runtime is a trusted simulation API. Local tasks operate on an
in-memory workspace, not real-world devices or accounts. The new research path
is offline and non-actuating. No clinical benefit, medical-device status, safe
physical control, reliable neural intent decoding or OS-level isolation is
established. Real-time asynchronous use, intended-user and caregiver studies,
independent longitudinal datasets and hardware validation remain necessary.

Current local verification is recorded in [RELEASE_AUDIT.md](RELEASE_AUDIT.md)
and [RELEASE_STATUS.json](RELEASE_STATUS.json). Remote GitHub Actions status
cannot be established by a local archive.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Adaptive research protocol](docs/ADAPTIVE_RESEARCH.md)
- [Results and limitations](RESULTS.md)
- [Safety model](docs/SAFETY_MODEL.md) and [claim boundaries](docs/CLAIM_BOUNDARIES.md)
- [Recorded EEG provenance](docs/RECORDED_EEG.md)
- [Existing runtime scope](docs/V2_IMPLEMENTED.md) and [original requirements](docs/REQUIREMENT_STATUS.json)
- [Historical release evidence](docs/history/v2-release/README.md)
