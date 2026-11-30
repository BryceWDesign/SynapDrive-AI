# Results and remaining gaps

## Offline recorded EEG, 3.0.0

The full report is `results/v3-recorded-eeg.json`. See
`docs/ADAPTIVE_RESEARCH.md` for the split, algorithms and label accounting.

| Arm | Mean participant balanced accuracy |
| --- | ---: |
| Original CSP-LDA | 49.52% |
| Full-label search | 46.53% |
| Active frozen | 44.66% |
| Active fixed logcov | 44.26% |
| Active prequential | 46.37% |
| Active shadow revision | 45.85% |
| Random frozen | 42.28% |
| Random fixed logcov | 41.62% |
| Random prequential | 45.39% |
| Random shadow revision | 43.19% |

Active frozen exceeds random frozen by 2.39 percentage points; paired
participant bootstrap 95% interval approximately -0.36 to +5.02 points. The
interval includes zero. Active frozen uses 42 rather than 60 personal
pre-audit labels but also uses population labels. It is not a controlled
claim of a 30% reduction in real calibration time at equivalent performance.
Full-label search also trails CSP-LDA. The existing decoder is retained.

Across 2,160 single-channel fault injections (nine alternatives on each of
240 epochs), the original quality analyzer excludes all 2,160. There are 1,620
eligible alternate-channel predictions, 873 correct and 747 incorrect; 540
are not eligible. The repeated predictions are not independent patients or
clinical observations. No alternate decoder enters the runtime.

For the active frozen arm, offline quality-screened selective prediction:

| Confidence threshold | Candidate non-rest predictions | Correct | Wrong | Rest false positives |
| --- | ---: | ---: | ---: | ---: |
| 0.5 | 20 | 9 | 11 | 8 |
| 0.7 | 4 | 2 | 2 | 1 |
| 0.9 | 0 | 0 | 0 | 0 |

These are not actual runtime admissions. The zero at 0.9 is complete abstention,
not successful safety or useful access. None of the new models is qualified for
operational use. There is no evidence of reliable neural access.

## Existing 2.0 runtime baseline

The historical fixed experiment reported 49.52% balanced accuracy; 7 simulated
admissions, 4 correct and 3 incorrect, with 233 abstentions. The current research
path does not modify the original model or canonical runtime. Historical source
verification and software records are in `docs/history/v2-release/`.

## Local software verification

See `RELEASE_AUDIT.md` for actual checks in this release. Software tests do not
validate clinical benefit, live physiological co-adaptation or physical safety.

## Unfinished research

The present work covers bounded representation search, supervised active label
selection, population transfer, delayed supervised revision and channel fault
investigation. It does not implement unrestricted representation invention,
clinical self-improvement, live signal learning, diagnosis, independent real-world
communication, multimodal hardware fusion, OS-enforced isolation, or autonomous
promotion into execution. Broader external cohorts, prospective protocols and
human studies are required. Original requirements remain documented in
`docs/REQUIREMENT_STATUS.json` with their historical 2.0 scope.
