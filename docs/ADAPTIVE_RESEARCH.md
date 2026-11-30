# Adaptive EEG research protocol

## Motivation and scope

Nonstationary EEG, calibration burden, cross-person variability and false
activation are barriers to practical assistive access. The research path is
separate from execution. It does not infer diagnoses, select clinical treatment,
claim access to subjective intent, or autonomously change the deployed decoder.

The design uses established covariance-based representations, supervised
adaptation and chronological evaluation. Relevant literature:

- Eder et al., *Benchmarking brain–computer interface algorithms: Riemannian
  approaches vs convolutional neural networks*, Journal of Neural Engineering
  (2024), https://doi.org/10.1088/1741-2552/ad6793.
- *Cross-variability decoding for motor imagery EEG signals: a comprehensive
  review* (2026), https://doi.org/10.3389/fnins.2026.1899645.
- *EDAPT: towards calibration-free BCIs with continual online adaptation*
  (2026), https://doi.org/10.1088/1741-2552/ae5689.
- *Generalizable neural decoding for clinically scalable brain-computer
  interfaces* (2026), https://doi.org/10.1038/s44385-026-00119-0.

These are research context, not claims of reproducing those studies or code.

## Data and partition

The included attributed PhysioNet EEGMMIDB 1.0.0 subset contains eight volunteers,
nine channels, 160 Hz, 480 samples per epoch and three labels (left, right,
rest). Each participant contributes 30 epochs per run. Dataset identity and
original EDF provenance are in `docs/RECORDED_EEG.md` and
`results/EEG_SOURCES.json`. The same data were used for the 2.0 study; R12 is
held out from the frozen model fitting procedure but is not unseen research data.

For each target participant:

1. Other participants' R04 epochs constitute the population prior (210 labels).
2. The target's R04 constitutes the acquisition pool (30 candidate epochs).
3. The first 15 R08 epochs select the representation by minimum log loss;
   the final 15 choose a scalar temperature from 0.5, 1, 2, 4, 8.
4. The target's R12 is scored in recorded annotation order. Frozen predictions
   never use R12 labels. Prequential arms are separate simulations that receive
   verified labels after predictions in groups of five.

Epoch transformations are independent of other epochs. Feature normalization
and classifier weights are fitted on prior and queried training data only.
The class order is left, rest, right. All models are regularized multinomial
logistic regression with fixed C=0.3. Population prior total weight is equivalent
to nine personal labels. Three representations use 8–13, 13–30 and 8–30 Hz:
log variance by channel; the upper triangle of the matrix logarithm of a
trace-normalized, shrunk covariance; and concatenation of the two. This is a
fixed, bounded search over candidate compositions, not unrestricted invention
or an implementation of a full Riemannian tangent-space pipeline.

## Arms

- Original CSP-LDA: all 30 target R04 labels, 30 R08 calibration labels, no prior.
- Full-label search: all 30 target R04 labels, 30 R08 labels and population prior.
- Active: 12 unique R04 labels revealed through a callback. The next query
  maximizes committee predictive entropy + Jensen–Shannon disagreement + 0.25
  times bounded nearest-selected distance in normalized power feature space.
- Random: same prior, models, label budget, selection/calibration split and seed;
  random sampling without replacement. This is one fixed random seed, not an
  estimate over many sampling policies.
- Fixed log-covariance: same queried observations without representation choice
  or scalar temperature calibration. Balanced accuracy comparison is unchanged
  by temperature, but log loss is not directly comparable.
- Prequential: test before training; each batch of five supplies explicit labels
  for the next refit. The original query set is retained and the latest 15 new
  labels are included. The original temperature remains fixed.
- Shadow revision: use the current model for predictions; after a batch with log
  loss above 1.0, fit a candidate on previously revealed labels. Compare both
  models on the next disjoint batch. Adopt only for subsequent research
  predictions if the shadow improves mean log loss by more than 0.05 and the
  comparison has five observations. This threshold is a research heuristic,
  not a statistical or clinical qualification. The frozen arm remains intact.

Active/random arms consume 42 personal labels before R12, not just 12. The
prequential arms additionally assume timely externally verified labels that may
not be available to a person in actual use. Selecting existing unlabeled epochs
is an offline analogue of active calibration, not a human task scheduler.

## Signal fault and selective prediction experiments

For each possible single missing channel, fit a separate reduced-channel
representation and decoder using the full development label budget before
predicting the final run. Zero one channel in each R12 epoch. The existing
quality analyzer must exclude precisely that channel; the original and reduced
windows must meet the existing quality heuristic (score >= 0.8 and no excluded
channels). Only then is the reduced decoder scored. The original quality gate
is never overridden; the alternate decoder has no operational qualification.

The report also contains offline counts for confidence thresholds 0.5, 0.7,
0.9 with mandatory quality screening and rest exclusion. These are epoch-level
false-positive counts, not false activations per hour or actual dispatches.
The full-window features are noncausal and do not demonstrate streaming latency.

## Evidence and reproducibility

The output includes dataset SHA-256, per-participant trial IDs, truth labels,
queries, selected family, development scores, numerical model fingerprints,
probabilities, shadow lineage, fault offsets, selective counts and aggregate
metrics. `python -m synapdrive_ai.v3 --verify PATH` checks recorded probabilities,
metrics, split identities, chronology and fault eligibility against the dataset.
It does not prove that probabilities came from a particular training execution;
rerun the experiment for that check. Numerical fingerprints may differ across
BLAS/scientific-library versions. Reports do not store executable models or
provide a model installation/promotion interface.

The paired participant bootstrap resamples eight participant-level differences
5,000 times using a fixed seed. It is descriptive and has limited power. The
research report contains all participants, not just successful ones. No
threshold or architecture is declared superior based on a single reused cohort.

## Remaining work

Independent multi-session and intended-user datasets, matched external baselines,
multiple random seeds, prospective calibration budgets, stronger representation
search, validated multimodal fusion, durable evidence correction, model artifact
persistence, OS-level isolation, physical safety and patient-centered evaluation
are needed before claiming practical adaptive assistive communication. The
existing runtime remains the only action path and remains simulation-only.
