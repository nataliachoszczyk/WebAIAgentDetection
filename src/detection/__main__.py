"""Run the full analysis of wad-031 on the data folder. See docs/detection.md.

Run: python -m src.detection [data folder] [--out results/detection]
"""

import argparse
from pathlib import Path

from src.detection import split


def main():
    parser = argparse.ArgumentParser(prog="python -m src.detection")
    parser.add_argument("data", nargs="?", default="data/shop")
    parser.add_argument("--out", default="results/detection")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    sessions, labels = split.load(args.data)
    labels.to_csv(out / "split.csv", index=False)
    counts = labels.pivot_table(index="group", columns="part", values="session", aggfunc="count", fill_value=0)
    print(counts.to_string())
    print(f"\n{len(labels)} sessions: {(labels.part == 'design').sum()} design, {(labels.part == 'test').sum()} test."
          f" Written: {out}")


if __name__ == "__main__":
    main()
