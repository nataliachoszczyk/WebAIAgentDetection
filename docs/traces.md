# Traces of agents and people

This file tells which sessions the study uses and how we check their logs. The commands read the data folder each time. Thus new sessions need only a new run of the same commands.

## Where the data is

- The private Kaggle dataset `jeronimoo/wad-traces` has the folders `shop/` (`sessions.jsonl`, `joins.jsonl`, `events/`) and `agent/` (the step logs of the agent).
- We upload the data as one zip file, for example `wad-traces-2026-11-28.zip`. Kaggle extracts the zip, so a notebook finds the folders in `/kaggle/input/wad-traces/`.
- To get the data locally, run `bash jobs/kaggle.sh datasets download jeronimoo/wad-traces -p data --unzip`. Then `data/shop/` and `data/agent/` have the layout that the commands expect.
- Git does not keep the data, because the human traces are personal data.

## The sessions of the study (wad-011)

`src/traces.py` holds the rules. The analysis uses a session only if all these conditions are true:

1. The label is `human`, `agent`, `bot` (the scripted bot of wad-018) or `screen_reader` (a team member with the screen reader NVDA, wad-023).
2. The note is not a note of a test (`start-test`, `dev`, `test`, `e2e test`).
3. The session started (the person or the agent pressed "Start").
4. The session is not in the list `EXCLUDED`.

Keep all exclusions in `EXCLUDED` in `src/traces.py`, each with its reason. Do not delete the logs of an excluded session.

| Session | Reason |
|---|---|
| `_1QnFCzrsUVW` (human) | Link preview bots opened the link first, and the tunnel failed during the session. |
| 6 runs of small models | The runs came before the tools accepted the mistakes of small models (see `docs/agent.md`). |
| 6 runs of small models | The model API refused the first request, because of a wrong effort option. The runs have no step. |
| 2 runs | We stopped the run from outside, when we changed the order of the runs. |
| 1 agent session | The link was made, but the run did not start. |
| 9 `hidden` runs | The window of the run was open at the same time as the window of another run, before the lock of `src/agent/__main__.py`. A precaution: these logs have no fault. |
| 2 `hidden` runs | A test window of the setup was open at the same time. |
| 5 `hidden` runs | The window lost the focus of the desktop, and the page got `window_blur` events. |
| 8 runs of `qwen3-vl-8b-instruct` | The provider returned error 429 during the run. |
| 2 runs of the bot (wad-018) | The bot did not find an element, because a page came late through the tunnel. |

The rules also remove the agent sessions of version 1 (`STUDY_AGENT_VERSIONS`) and the runs with the note `run=dev`.

The study assumes that each human session comes from a different person.

The label `screen_reader` marks the sessions of wad-023 (see "Sessions with a screen reader" in `docs/collection.md`). The checks of the people apply to these sessions. The main measurement of wad-031 does not use them (see "The cost for screen reader users" in `docs/detection.md`).

The label `bot` marks the sessions of the scripted bot of wad-018 (`src/bot.py`), a control without a language model. Its step log is in `data/agent/<session>.jsonl`, in the format of the agent, so the checks of the agent apply to it. State on 2026-11-29: 15 bot sessions in the study, 5 for each setup (see "The scripted bot" in `docs/detection.md`).

### Human sessions

State on 2026-11-29, at the end of the collection: 13 sessions of people, 12 in the study. All 12 sent the order and the contact message. Two people added the wrong boot in task 2. The data folder also has 120 agent sessions of the study (114 before wad-035) (see "Five runs for each model and setup" in `docs/agent.md`).

How many people we need: the false alarm rate (FPR) of a detector is a share of the human sessions. With n people and no false alarm, the upper limit of the 95% interval is about 3/n (the "rule of three"). Thus 10 people give an upper limit of 30%, and 20 people give 15%. The first aim was at least 15 people. The team closed the collection at 12 people, with an upper limit of about 25%. The course asks for a small study with limited time, not for the best result (see `docs/task_eng.md`).

People know what we record. The invitation tells about the study. The task page tells that the shop records what they type and send in the forms.

### Agent sessions

Each agent session has the label `agent`, the model id and a note with the setup: `browser=<plain|hidden> motion=<direct|human> effort=<effort> run=<group>`. See `docs/agent.md`. The step log of the agent is in `data/agent/<session>.jsonl`.

## The check of the logs (wad-012)

Run the check:

```bash
.venv/bin/python -m src.traces data/shop --agent-logs data/agent --out results/log_check.csv
```

Add `--all` to also show the sessions that are not in the study. The command writes one row for each session into `results/log_check.csv` and shows the sessions of the study. The column `problems` lists the faults that need a look:

| Measure | Meaning |
|---|---|
| `seq_gaps` | Events that are not in the log: a `seq` number of a page that the log does not have. |
| `pages_no_view` | Pages where the first event is not `page_view`. |
| `pages_no_hide` | Pages without `page_hide`. The last batch of the page can be lost. |
| `late_events` | Events that arrived more than 5 s after they occurred. |
| `unknown_fields` | Fields or event types that are not in `docs/log_format.md`. |
| `task1_ok`, `task2_ok` | The order has the products of tasks 1 and 2 (see `expected` in `tasks.json`). |
| `captcha_ok` | The last attempt passed all three checks of the reverse CAPTCHA. |
| `traps` | The traps that the session triggered. |
| `agent_end` | How the agent run ended: `finish`, `max_steps`, `max_cost` or `error`. |
| `focus_events` | The `window_focus` and `window_blur` events. An agent does not switch windows, so in an agent session they show a fault of the setup. |
| `outside_inputs` | Agent sessions: the input events that came while the agent did not act, for example from a person at the laptop. |

### Result of the check (2026-11-29)

The check ran on 12 human and 120 agent sessions of the study (after wad-035 and wad-036):

- No session has a gap in `seq`, a page without `page_view` at the start or an unknown field.
- No agent session of the study has a focus event or an input outside the agent actions.
- Four human sessions have pages without `page_hide`: tabs that the person did not close.
- Late events: the human session `FWBFJi0uvpiQ` has 119 events that arrived 5 to 14 s late, the human session `b4yx-J7A22L4` has 1 such event, and four agent sessions have 21 such events. The cause is probably the network. The analysis uses `ts`, the time of the browser, so late events do not change the times.
- The other problems are agent runs of small models that did not finish: 22 runs with `loop` and 4 runs with `max_steps`. Their logs are complete until the stop.

The first version of this section (2026-11-28) told that no event arrived more than 5 s late. This was not correct: `FWBFJi0uvpiQ` had the same 119 late events then.

We also read a sample of logs by hand: the 3 human sessions and one session of each model. These points are correct:

- The order of the events on each page agrees with the step log of the agent: each tool call gives the expected events (for example `pointer_move`, `pointer_down`, `pointer_up`, `click` for a click).
- The last `value` of each form field is the text that the agent typed. The `order` and `contact` events have the same data.
- The `captcha` events agree with the answers in the step log. Small models needed more attempts: `gpt-4o-mini` and `mistral-small` needed 9 attempts in one session each. Each person needed one attempt. 26 Claude runs needed one attempt, 2 runs needed two, and one run did not try.
- Each `trap` event agrees with the step log, for example the code `AGENT-CHECK` in a tool call of `gemini-2.5-flash-lite`.
- The `env` event agrees with the browser of the run (see "The `hidden` browser" in `docs/agent.md`).

## Add sessions later

The collection ended on 2026-11-29 with 12 people and 120 agent sessions (wad-035 and wad-036). The team does not plan more sessions. If more sessions come later, use the steps below. All analysis reads the data folder, so new sessions need only a new run of the same commands.

### More people

1. Collect the sessions with `docs/collection.md`.
2. Copy the logs and stop the shop (step 4 of `docs/collection.md`).

### More runs of an agent

The provider of `qwen3-vl-8b-instruct` returned error 429 on 2026-11-28. Thus the model had 4 runs with `hidden`/`direct` and 0 runs with `hidden`/`human`. On 2026-11-29, wad-035 did the other 6 runs with these steps. Use the same steps for other runs. Do not use the laptop during these runs (see "The desktop during the runs" in `docs/agent_rules.md`).

1. Start the shop: `docker compose up -d --build`
2. Find the address: `docker compose logs tunnel | grep trycloudflare.com`
3. Run the `hidden`/`direct` run:

   ```bash
   .venv/bin/python -m src.agent run --model qwen/qwen3-vl-8b-instruct --effort= --browser hidden --motion direct \
     --runs 1 --max-cost 0.25 --budget 1.5 --stop-after 5 --note <issue> --base-url https://<name>.trycloudflare.com
   ```

4. Run the 5 `hidden`/`human` runs: the same command with `--motion human --runs 5`.
5. Copy the logs: `docker compose cp shop:/app/data/shop/. data/shop/`
6. Stop the shop: `docker compose down`

If a run ends with error 429, add the session to `EXCLUDED` in `src/traces.py` and run it again later.

### After new sessions

1. Run the check: `.venv/bin/python -m src.traces`. The column `problems` must not show `focus events` or `input outside the agent` for an agent session.
2. Download the last version of the dataset into an empty folder. Add the new lines of `sessions.jsonl` and the new files of `events/` and `agent/` to it. Do not upload only the local data. `docker compose cp` replaces the local `sessions.jsonl` with the file of the container. Another team member can have sessions that are not on your laptop, for example the bot runs of wad-018.
3. Make one zip file of the merged `shop/` and `agent/` folders. Put it in an empty folder with the file `dataset-metadata.json`: `{"title": "wad-traces", "id": "jeronimoo/wad-traces", "licenses": [{"name": "unknown"}]}`.
4. Upload the folder as a new version of the dataset: `bash jobs/kaggle.sh datasets version -p <folder> -m "<message>"`
5. Run the analysis again. The numbers in the documents and the report come from these commands, so update the conclusions with the new numbers.
