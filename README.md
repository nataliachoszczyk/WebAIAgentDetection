# Detection of LLM Web Agents

This project examines how a web site can distinguish an LLM browser agent from a human. We look at the problem from the side of the defender.

- Task: [`docs/task_eng.md`](docs/task_eng.md) (Polish original: [`docs/task.md`](docs/task.md))
- Worklog: [`docs/WORKLOG.md`](docs/WORKLOG.md)
- Kaggle method: [`KAGGLE.md`](KAGGLE.md)

## Test page

The test page is a small web shop for shoes ("Pace & Sole"). Agents and people do the same four tasks on it. The page records the events of each session, and it has traps and a reverse CAPTCHA.

- Description of the page, the tasks, the traps and the reverse CAPTCHA: [`docs/test_page.md`](docs/test_page.md)
- Format of the event logs: [`docs/log_format.md`](docs/log_format.md)
- Code: [`src/shop/`](src/shop/)

### Install

Use Python 3.12 and uv.

1. Make the environment: `uv venv --python 3.12 .venv`
2. Install the packages: `uv pip install --python .venv -r requirements.txt`
3. Install Chromium for Playwright: `.venv/bin/playwright install chromium` (on Windows: `.venv\Scripts\playwright install chromium`)

### Run the tests

Run `.venv/bin/python -m pytest`. The browser tests do all four tasks in headless Chromium, Firefox and WebKit. To install Firefox and WebKit, run `.venv/bin/playwright install firefox webkit`. WebKit also needs system libraries: `sudo .venv/bin/playwright install-deps webkit`. A test for a browser that cannot start is skipped.

### Run the shop

1. Start the server: `.venv/bin/python -m src.shop serve --port 8000`
2. Make a session link for a person: `.venv/bin/python -m src.shop new-session --label human`
3. Make a session link for an agent: `.venv/bin/python -m src.shop new-session --label agent --model <model id>`
4. Open the link in a browser. The session starts on the task page.

To give one link to a group of people, make a join link: `.venv/bin/python -m src.shop new-join --label human --max 15 --until <YYYY-MM-DD>`. Each new browser gets its own session. To see the progress, run `.venv/bin/python -m src.shop status`.

The server writes the logs into `data/shop/`. Git does not keep this folder. For a public HTTPS address, see "Hosting" in [`docs/test_page.md`](docs/test_page.md).

To load all logs into one pandas DataFrame, use `src.shop.store.load_events("data/shop")`.

## Traces of agents and people

The agent does the four tasks through a model API. People do the same tasks through the same public address.

- The agent, its tools and its runs: [`docs/agent.md`](docs/agent.md)
- Rules and limits for the agents of the study: [`docs/agent_rules.md`](docs/agent_rules.md)
- Collection of human traces: [`docs/collection.md`](docs/collection.md)
- The sessions of the study and the check of the logs: [`docs/traces.md`](docs/traces.md)
- Code: [`src/agent/`](src/agent/), [`src/traces.py`](src/traces.py)

### Run the agent

The agent needs `OPENROUTER_API_KEY` in `.env`.

1. Start the public shop: `docker compose up -d --build`. Find its address in `docker compose logs tunnel`.
2. Check the spend of the key: `.venv/bin/python -m src.agent spend`
3. Run the agent: `.venv/bin/python -m src.agent run --model anthropic/claude-haiku-5.5 --base-url https://<name>.trycloudflare.com --runs 3 --note wad-009`
4. Copy the logs and stop the shop: `docker compose cp shop:/app/data/shop/. data/shop/`, then `docker compose down`.

Options of the run: `--browser plain|hidden`, `--motion direct|human`, `--effort`, `--max-steps`, `--max-cost`, `--budget`, `--stop-after`. See [`docs/agent_rules.md`](docs/agent_rules.md).

Do not use the laptop during runs with `--browser hidden`. The page records the focus of the window (see "The desktop during the runs" in [`docs/agent_rules.md`](docs/agent_rules.md)).

### Check the logs

1. Download the private Kaggle dataset into `data/`: `bash jobs/kaggle.sh datasets download jeronimoo/wad-traces -p data --unzip` (see [`docs/traces.md`](docs/traces.md)).
2. Run `.venv/bin/python -m src.traces`. The command writes `results/log_check.csv` and `results/session_summary.csv`.
3. Make the videos of the sessions: `.venv/bin/python -m src.replay data/shop --out data/replay`

## Detection of the agent

Four methods find the agent from the logs: the webdriver baseline, the traps, the reverse CAPTCHA and the behavior. A scripted bot without a model is the control.

- Methods, measurement and results: [`docs/detection.md`](docs/detection.md)
- Code: [`src/detection/`](src/detection/), [`src/bot.py`](src/bot.py)
- Results: [`results/detection/report.md`](results/detection/report.md) (tables, figures and captions) and [`notebooks/detection.ipynb`](notebooks/detection.ipynb)

### Reproduce the results

1. Download the private Kaggle dataset into `data/`: `bash jobs/kaggle.sh datasets download jeronimoo/wad-traces -p data --unzip`
2. Check the logs: `.venv/bin/python -m src.traces`
3. Run the full analysis: `.venv/bin/python -m src.detection data/shop`

The command splits the sessions, computes the features, fits and measures the detectors, and writes all tables, figures and `report.md` into `results/detection/`. It takes about 2 minutes on a laptop. After new sessions, download the new version of the dataset and run steps 2 and 3 again. On Windows, use `.venv\Scripts\python` and set `PYTHONUTF8=1`.

### Run the scripted bot

1. Start the public shop (see "Run the agent").
2. Run 5 runs: `.venv/bin/python -m src.bot --sessions <data folder of the shop> --base-url https://<name>.trycloudflare.com --browser plain --motion direct --runs 5 --note wad-018`
3. Stop the shop. Run `.venv/bin/python -m src.traces` and check the column `problems`.

See "The scripted bot" in [`docs/detection.md`](docs/detection.md).

## Comparison across models and the cost for screen reader users

The study has 8 models of 5 providers, with 5 runs for each model and setup. Two more questions use the same data:

- Transfer: does a detector that is fitted on some models find a new model?
- Screen readers: does a detector give a false alarm for a person with a screen reader?

Documents:

- "Transfer to new models" and "The cost for screen reader users" in [`docs/detection.md`](docs/detection.md)
- Sessions with a screen reader: "Sessions with a screen reader" in [`docs/collection.md`](docs/collection.md)
- Code: [`src/detection/transfer.py`](src/detection/transfer.py), [`src/detection/screen_reader.py`](src/detection/screen_reader.py), [`src/a11y.py`](src/a11y.py)

### Reproduce the results

1. Do the steps of "Reproduce the results" in "Detection of the agent". `python -m src.detection` also writes the tables and figures of the transfer (`transfer_*.csv`, `fig_transfer_*.png`) and of the screen reader sessions (`screen_reader_*.csv`, `fig_screen_reader*.png`).
2. Check which traps a screen reader reads: `.venv/bin/python -m src.a11y`. The command reads the accessibility tree of Chromium and writes `results/a11y/`. It needs no data.
3. Show all results in one notebook: `cd notebooks && ../.venv/bin/jupyter nbconvert --to notebook --execute --inplace detection.ipynb`

A screen reader session uses the label `screen_reader`: `.venv/bin/python -m src.shop new-session --label screen_reader`. No detector uses these sessions for its fit.
