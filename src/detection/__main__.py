"""Run the full analysis of wad-031, wad-022 and wad-023 on the data folder. See docs/detection.md.

Run: python -m src.detection [data folder] [--out results/detection] [--a11y results/a11y]
"""

import argparse
from pathlib import Path

import pandas as pd

from src.detection import detectors, evaluate, report, screen_reader, split, transfer


def methods():
    ablation = [detectors.Behavior(group) for group in detectors.BEHAVIOR_GROUPS]
    return [detectors.Baseline(), detectors.Traps(), detectors.Captcha(), detectors.Behavior(), *ablation]


# The three detection layers of the task, without the fingerprint of the baseline.
LAYERS = ["traps", "captcha", "behavior"]


def show(table):
    table = table.copy()
    table["rate"] = table.apply(lambda r: f"{r.flagged}/{r.sessions} = {r.rate:.0%} [{r.low:.0%}, {r.high:.0%}]", axis=1)
    return table.pivot_table(index="method", columns=["scheme", "who"], values="rate", aggfunc="first", sort=False)


def main():
    parser = argparse.ArgumentParser(prog="python -m src.detection")
    parser.add_argument("data", nargs="?", default="data/shop")
    parser.add_argument("--out", default="results/detection")
    parser.add_argument("--a11y", default="results/a11y", help="the output folder of python -m src.a11y")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    sessions, labels = split.load(args.data)
    labels.to_csv(out / "split.csv", index=False)
    detectors_ = methods()
    pred = evaluate.predict(detectors_, sessions, labels)
    pred = evaluate.combine(pred, "any layer", LAYERS)
    pred.drop(columns=["model", "browser", "motion"]).to_csv(out / "predictions.csv", index=False)
    rates = evaluate.rate_table(pred)
    rates.to_csv(out / "rates.csv", index=False)
    group_rates = evaluate.rate_table(pred, by=["group"])
    group_rates.to_csv(out / "rates_by_group.csv", index=False)
    features, weights = evaluate.fitted_details(detectors_, sessions, labels)
    for name, table in features.items():
        table.to_csv(out / f"features_{name}.csv", index=False)
    weights.to_csv(out / "weights.csv", index=False)
    hits = evaluate.trap_hits(pred, sessions)
    hits.to_csv(out / "trap_hits.csv", index=False)
    people = evaluate.people_table(pred)
    people.to_csv(out / "people.csv", index=False)
    missed = evaluate.missed_table(pred)
    missed.to_csv(out / "missed.csv", index=False)
    captions = report.write(out, labels, pred, rates, group_rates, hits, features, weights, people, missed)
    captions.update(transfer.write(out, sessions, labels, pred))
    captions.update(screen_reader.write(out, args.data, args.a11y, detectors_, sessions, labels, pred, LAYERS))

    with pd.option_context("display.width", 250, "display.max_columns", 20):
        print(show(rates).to_string())
    for name, caption in captions.items():
        print(f"\n{name}: {caption}")
    print(f"\n{len(labels)} sessions: {(labels.part == 'design').sum()} design, {(labels.part == 'test').sum()} test."
          f" Written: {out}")


if __name__ == "__main__":
    main()
