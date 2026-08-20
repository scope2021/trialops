"""CLI: python -m trialops run --protocol ... --n 120 --seed 7 --out out/"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from trialops import __version__
from trialops.simulate import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trialops",
        description=(
            "Protocol-as-code kernel for clinical trial operations. "
            "Synthetic data only; not a validated EDC/IRT/eTMF system."
        ),
    )
    parser.add_argument("--version", action="version", version=f"trialops {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="Simulate a screened cohort and write artifacts")
    run.add_argument("--protocol", required=True, help="Path to protocol YAML")
    run.add_argument("--n", type=int, default=120, help="Screened sample size")
    run.add_argument("--seed", type=int, default=7, help="RNG seed (population + randomization)")
    run.add_argument("--out", default="out", help="Output directory")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "run":
        if args.n < 1:
            print("error: --n must be >= 1", file=sys.stderr)
            return 2
        result = run_pipeline(
            protocol_path=Path(args.protocol),
            n=args.n,
            seed=args.seed,
            out_dir=Path(args.out),
        )
        print(
            f"trialops {__version__}  {result.protocol_id}  "
            f"screened={result.n_screened}  randomized={result.n_randomized}  "
            f"queries={result.n_queries}"
        )
        for arm_id, n in sorted(result.arm_counts.items()):
            print(f"  arm {arm_id}: {n}")
        print(f"  TLF: {result.r_status}")
        print(f"  wrote {result.out_dir}/")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
