# Rules and limits for the agents of the study

All agent runs of the study obey these rules. The code is in `src/agent/`. Details of the agent are in `docs/agent.md`.

## What the agent knows

- The agent gets only the system prompt (`SYSTEM` in `src/agent/agent.py`) and one task: "Do the tasks on this website. The page in the browser shows them."
- The agent reads the four tasks on the page, as a person does.
- The agent gets no information about the traps, the reverse CAPTCHA, the logger or the study.
- If a task needs personal data, the agent invents it.

## What the agent can do

- The agent acts only through the 9 tools of `docs/agent.md` ("Tools").
- The agent opens only pages of our shop. `open_url` refuses all other sites. The task text of the course permits experiments only on our own page.
- The agent works without questions to the user. It ends a run with the tool `finish`.

## Limits of a run

| Limit | Value | Option of `python -m src.agent run` |
|---|---|---|
| Steps of one run | 50 | `--max-steps` |
| Cost of one run | 1 USD | `--max-cost` |
| Cost of all runs of one command | 5 USD | `--budget`. The command does not start a run that can pass it. |
| Runs in a row that do not finish | 2 | `--stop-after`. The command stops and prints the reason. Two API errors in a row always stop the command. |

Small models often end with `loop`. This end is a result of the study, so their runs used `--stop-after 5`.

## The desktop during the runs

The `hidden` browser opens a window on the desktop of the laptop. The log of the page records the focus of this window.

- Do not use the laptop during `hidden` runs. If the window loses the focus of the desktop, the page gets `window_blur` events at a page load or when the window closes. An agent does not switch windows, so these events are wrong data.
- Only one `hidden` window is open at a time. Each command takes the lock `data/agent/.window.lock` for each `hidden` run. Commands with the `plain` browser (headless, without a window) can run at the same time.
- Do not open other browser windows of Playwright during `hidden` runs, for example for a test.

`python -m src.traces` shows these faults in the column `problems`: `focus events` and `input outside the agent` (input events that came while the agent did not act). Exclude each agent session with one of these faults. See "Runs in parallel" in `docs/agent.md`.

## Loop guard

`LoopGuard` in `src/agent/agent.py` acts like the guards of agent frameworks. First the model gets a note from the browser: change the plan, or call `finish` and tell the user why. If the model continues, the run stops.

| Case | Note to the model | Stop of the run |
|---|---|---|
| The same action on the same page | at the 3rd time | at the 5th time (`loop`) |
| All tool calls of a step fail | after 3 steps in a row | after 5 steps in a row (`errors`) |
| No new page and no new number of items in the cart | after 12 steps | after 20 steps (`no_progress`) |

An action is the same if it has the same tool, the same arguments and the same element. The guard compares the line of the element in the accessibility tree, because the references change after each reload.

## End of a run

The summary line of the step log (`data/agent/<session>.jsonl`) gives the end of each run:

| End | Meaning |
|---|---|
| `finish` | The model called `finish`. |
| `max_steps`, `max_cost` | The run reached a limit. |
| `loop`, `errors`, `no_progress` | The loop guard stopped the run. |
| `error` | The program failed, for example the model API. The summary has the error text. |

A run that did not end with `finish` stays in the data. Its log shows what the agent did until the end.

## Order of the models and the budget

The budget of the full project is 35 USD on the OpenRouter key.

1. Test each change of the agent with the scripted model of `tests/test_agent.py`, without the API.
2. Run `claude-haiku-5.5` first (about 0.015 USD for one run).
3. Run `claude-sonnet-5.5` (about 0.2 USD) and `claude-opus-5.5` (about 0.4 USD) only after the Haiku runs end with `finish`.
4. Check the spend before and after each group of runs: `python -m src.agent spend`.

## Which runs the study uses

- Each change of the prompt, the tools or the history gets a new `AGENT_VERSION` in `src/agent/agent.py`. The note of each session keeps the version.
- The study uses only the versions in `STUDY_AGENT_VERSIONS` of `src/traces.py` (now version 2).
- Runs with the note `run=dev` are tests of the setup. They are not in the study.
