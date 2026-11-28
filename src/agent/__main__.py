"""Command line of the agent. Run `python -m src.agent --help`. See docs/agent.md."""

import argparse
import contextlib
import json
import subprocess
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

from .agent import AGENT_VERSION, run_episode
from .browser import BROWSERS, MOTIONS
from .model import Model, spend


def new_link(args):
    """Make a session link with the label `agent`. The note keeps the setup of the run."""
    note = (f"browser={args.browser} motion={args.motion} effort={args.effort or 'none'} agent={AGENT_VERSION}"
            f" run={args.note}")
    if args.sessions == "docker":
        command = ["docker", "compose", "exec", "-T", "shop", "/usr/bin/python3", "-m", "src.shop", "new-session",
                   "--label", "agent", "--model", args.model, "--note", note, "--base-url", args.base_url]
        return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip().splitlines()[-1]
    from src.shop.store import Store

    return f"{args.base_url.rstrip('/')}/s/{Store(args.sessions).new_session('agent', args.model, note)}"


@contextlib.contextmanager
def one_window(args):
    """Let only one command at a time open a window. Two windows on one desktop change the focus events of each other."""
    if args.browser != "hidden" or fcntl is None:
        yield
        return
    Path(args.out).mkdir(parents=True, exist_ok=True)
    with open(Path(args.out) / ".window.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def main():
    parser = argparse.ArgumentParser(prog="python -m src.agent")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("spend", help="show the spend of the OpenRouter key")
    run = commands.add_parser("run", help="run the agent for one or more sessions")
    run.add_argument("--model", required=True, help="for example anthropic/claude-haiku-5.5")
    run.add_argument("--effort", default="medium", help="the effort of the model, or an empty text for none")
    run.add_argument("--api", default="openrouter", choices=["openrouter", "kaggle"])
    run.add_argument("--browser", default="plain", choices=BROWSERS)
    run.add_argument("--motion", default="direct", choices=MOTIONS)
    run.add_argument("--link", help="a session link; else the command makes a new link for each run")
    run.add_argument("--sessions", default="docker",
                     help="where to make the links: `docker` (the public shop) or the data folder of a local shop")
    run.add_argument("--base-url", default="http://localhost:8000", help="the address of the shop in the links")
    run.add_argument("--note", default="dev", help="the name of the group of runs, for example wad-009")
    run.add_argument("--runs", type=int, default=1)
    run.add_argument("--max-steps", type=int, default=50)
    run.add_argument("--max-cost", type=float, default=1.0, help="USD for one run")
    run.add_argument("--budget", type=float, default=5.0, help="USD for all runs of this command")
    run.add_argument("--stop-after", type=int, default=2,
                     help="stop after this number of runs in a row that do not finish; an API error stops after 2")
    run.add_argument("--out", default="data/agent", help="the folder for the step logs")
    args = parser.parse_args()

    if args.command == "spend":
        print(json.dumps(spend()))
        return
    model = Model(args.model, effort=args.effort or None, api=args.api)
    total, failed, errors = 0.0, 0, 0
    for i in range(args.runs):
        if total + args.max_cost > args.budget:
            print(f"Stop: the next run can pass the budget ({total:.3f} of {args.budget} USD used).")
            break
        with one_window(args):
            link = args.link or new_link(args)
            session = link.rstrip("/").rsplit("/", 1)[-1]
            print(f"Run {i + 1}/{args.runs}: session {session}", flush=True)
            summary = run_episode(model, link, Path(args.out) / f"{session}.jsonl", args.browser, args.motion,
                                  args.max_steps, args.max_cost, seed=session)
        total += summary["cost"]
        failed = 0 if summary["end"] == "finish" else failed + 1
        errors = errors + 1 if summary["end"] == "error" else 0
        # A loop of a small model is a result of the study, but an API error is a fault of the setup.
        if failed >= args.stop_after or errors >= 2:
            print(f"Stop: {failed} runs in a row did not finish. Look at the step logs before more runs.")
            break
        print(json.dumps({k: summary.get(k) for k in ("end", "steps", "cost", "seconds", "error", "finish")},
                         ensure_ascii=False), flush=True)
    print(f"Cost of all runs: {total:.4f} USD")


if __name__ == "__main__":
    main()
