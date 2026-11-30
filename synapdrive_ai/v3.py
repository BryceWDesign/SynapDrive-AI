"""Run the offline adaptive EEG research campaign; no command execution."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path,
                        default=Path(__file__).parent / "assets/recorded_eeg.npz")
    parser.add_argument("--out", type=Path, default=Path("results/v3-reproduced.json"))
    parser.add_argument("--budget", type=int, default=12)
    parser.add_argument("--verify", type=Path, help="verify a previously generated report")
    args = parser.parse_args()
    from synapdrive_ai.research.campaign import evaluate
    from synapdrive_ai.research.verify import verify

    if args.verify:
        verify(json.loads(args.verify.read_text(encoding="utf-8")), args.dataset)
        print("Report verified against dataset, recorded probabilities and split identities.")
        return 0
    report = evaluate(args.dataset, args.budget)
    verify(report, args.dataset)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["aggregate_balanced_accuracy"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
