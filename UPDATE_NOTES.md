# Updating a 2.0 checkout

Keep the existing `.git` directory and remote configuration. Copy the contents
of the 3.0 archive into the project checkout, preserving hidden files. The
historical 2.0 release records now live in `docs/history/v2-release/`. Remove
these retired root-level result paths if left over after copying:

- `results/coverage.json`, `results/demo.json`, `results/installed-wheel.json`
- `results/publication-verification.json`, `results/tests-summary.json`

Do not remove the EEG data, source provenance, existing models, or current
`results/software-validation.json`. Install with
`python -m pip install -e ".[dev,eeg]"` and run the README verification commands.
Review `git status` before committing. The archive contains no Git history or
claim of a successful remote workflow.
