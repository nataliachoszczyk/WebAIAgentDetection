"""Run the full analysis of wad-031 on the data folder. See docs/detection.md.

Run: python -m src.detection [data folder] [--out results/detection]
"""

import argparse
from pathlib import Path

import pandas as pd

from src.detection import detectors, evaluate, split


def methods():
    return [detectors.Baseline(), detectors.Behavior(), detectors.Traps(), detectors.Captcha()]


def show(table):
    table = table.copy()
    table["rate"] = table.apply(lambda r: f"{r.flagged}/{r.sessions} = {r.rate:.0%} [{r.low:.0%}, {r.high:.0%}]", axis=1)
    return table.pivot_table(index="method", columns=["scheme", "who"], values="rate", aggfunc="first", sort=False)


def main():
    parser = argparse.ArgumentParser(prog="python -m src.detection")
    parser.add_argument("data", nargs="?", default="data/shop")
    parser.add_argument("--out", default="results/detection")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    sessions, labels = split.load(args.data)
    labels.to_csv(out / "split.csv", index=False)
    detectors_ = methods()
    pred = evaluate.predict(detectors_, sessions, labels)
    pred.drop(columns=["model", "browser", "motion"]).to_csv(out / "predictions.csv", index=False)
    rates = evaluate.rate_table(pred)
    rates.to_csv(out / "rates.csv", index=False)
    evaluate.rate_table(pred, by=["group"]).to_csv(out / "rates_by_group.csv", index=False)
    features, weights = evaluate.fitted_details(detectors_, sessions, labels)
    for name, table in features.items():
        table.to_csv(out / f"features_{name}.csv", index=False)
    weights.to_csv(out / "weights.csv", index=False)
    evaluate.trap_hits(pred, sessions).to_csv(out / "trap_hits.csv", index=False)

    with pd.option_context("display.width", 250, "display.max_columns", 20):
        print(show(rates).to_string())
    print(f"\n{len(labels)} sessions: {(labels.part == 'design').sum()} design, {(labels.part == 'test').sum()} test."
          f" Written: {out}")


if __name__ == "__main__":
    main()
