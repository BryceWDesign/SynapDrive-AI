# Local release verification: 3.0.0

Executed on Linux x86_64, Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0,
scikit-learn 1.8.0. The original source archive manifest verified before changes.

| Check | Observed result |
| --- | --- |
| Full pytest suite | 243 passed (225 existing, 18 new); no failures or skips |
| Coverage | 72.30% combined statement/branch coverage (CI threshold 50%) |
| Warnings | 128 SQLite connection ResourceWarnings from existing runtime |
| Compile | `compileall` succeeded |
| Software release validator | All six checks passed; 120 fault cases; 933 recoverable plant states; 800 concurrent cycles |
| Wheel | Built with installed setuptools; installed into a separate directory |
| Installed wheel | Version 3.0.0, v2 demo, v3 report verification and full v3 campaign passed outside source checkout |
| Reproduction | Installed-wheel v3 report exactly matched the archived JSON on the local environment |
| Source preservation | 127 original Python files byte-identical; only original Python change was package version |
| Licensing and dataset | Original Apache-2.0 license and bundled EEG data byte-identical |
| Ruff and Pyright | Not run: tools unavailable; dependency download failed due to network/DNS restriction |
| Source distribution | Not built |
| Remote GitHub Actions | Not run or verified |

The original runtime's SQLite resource warnings remain unresolved; no warnings
were suppressed. CI retains the existing lint, type checking, coverage and
software validation requirements and adds archived research-evidence verification.
The new pytest campaign executes the adaptive research against bundled data.

The research models are not authorized for execution. Their measured balanced
accuracy is below the existing CSP baseline. See `RESULTS.md` for full negative
findings. Passing these software checks does not establish clinical readiness.
