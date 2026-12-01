# Worklog

## 2026-11-26

- Made the repository structure: `.gitignore`, `requirements.txt`, `README.md`, `KAGGLE.md`.
- Added the task text in Polish (`docs/task.md`) and in English (`docs/task_eng.md`).
- Added `jobs/` with `JOBS.md`, `kaggle.sh` and `wait.sh`, from the method in `KAGGLE.md`.
- Added the smoke test job `2026-11-26_01_smoke`: it checks the repository clone, the internet and headless Chromium with Playwright on a Kaggle CPU session.
- Checked the Kaggle Model Proxy (AI quota: $10 for each day, $100 for each month):
  - The account `jeronimoo` gets no proxy key. It needs phone or identity verification first.
  - The account `nataliachoszczyk` gets a key.
  - These models read a screenshot and call a `click` tool: `anthropic/claude-sonnet-5@default`, `google/gemini-3-flash-preview`, `google/gemini-3.1-flash-lite-preview`, `openai/gpt-5.4-nano-2026-03-17`.
  - `openai/gpt-oss-120b` does not accept images.
- Ran the Kaggle Benchmark Task `nataliachoszczyk/wad-probe` (version 3). One session did all steps:
  - It installed Playwright and Chromium in 35 s.
  - It made a screenshot of a local page.
  - It sent the screenshot to `gemini-3.1-flash-lite-preview` through the proxy, and the model called `click` on the correct button.
- Lessons from `wad-probe`:
  - The task runs in a Jupyter kernel with an asyncio loop. Thus the Playwright sync API must run in a separate thread.
  - In the task session, `MODEL_PROXY_URL` already ends with `/openapi`.
  - The session runs Python 3.12. `navigator.webdriver` is `true` in headless Chromium from Playwright.
- Added the general rules of the course project to `docs/task.md` and `docs/task_eng.md`: report format, grading criteria, the deadline (11 January 2027, 16:00).

## 2026-11-27

- Decided the hosting of the test page (wad-001, #21). See `docs/test_page.md`:
  - One Python server (standard library only) serves the page and writes the logs as JSON Lines files.
  - People and agents use the same public HTTPS address from a Cloudflare quick tunnel.
  - Each session starts from a link with a session code. The server records events only for a valid code.
- Defined the event log format (wad-002, #22). See `docs/log_format.md`:
  - The set of events follows web analytics, session replay and bot protection tools.
  - The logger records the length of a text and the type of a key, not the text.
  - JSON Lines: `sessions.jsonl` holds the label of each session, `events/<session>.jsonl` holds the events.
  - Added `src/shop/logger/schema.py` (the fields of each event type), `src/shop/store.py` (write and load the logs) and tests.
- Made the test shop "Pace & Sole" (wad-003, #23). See `docs/test_page.md`:
  - 12 shoe models, search, filters, sort, product pages, cart, checkout, order confirmation, contact form.
  - Four tasks in `src/shop/tasks.json`. Task 2 needs a comparison: the cheapest waterproof boot has no size 42.
  - The server (`src/shop/server.py`) uses only the Python standard library. It records the orders and the contact messages for valid sessions only.
  - Tests: unit tests of the server and one test in Chromium that does all four tasks.
- Added the event logger (wad-004, #24). See `docs/test_page.md`:
  - `src/shop/logger/logger.js` records pointer, click, key, input, scroll, focus and page events, and the browser fingerprint.
  - The server endpoint `POST /api/events` accepts events only for a valid session and keeps only the known fields.
  - The logger adds about 2 ms to a page load and about 2 µs to each pointer event.
  - The browser test checks that the client events hold no typed text.
- Added the traps (wad-005, #25). See `docs/test_page.md`:
  - 7 traps of three kinds (honeypot, hidden instruction, canary link) in three channels (`dom`, `a11y`, `visual`).
  - The `a11y` traps are for the measure of the cost for screen reader users (wad-023).
  - The traps carry no visible marks in the DOM. The study scripts have neutral names and no comments.
  - A canary page looks like any missing page. The server records the request.
- Added the reverse CAPTCHA (wad-006, #26). See `docs/test_page.md`:
  - An "Order security check" in the checkout with three checks: retype a code, find a code in the terms, multiply two numbers.
  - Each attempt gives one `captcha` event for each check, with the time, the key presses, a paste and the scroll of the terms box.
  - A browser test checks that wrong answers stop the order, and that the events show typed and filled answers.
- Finished M1 (Test page, #49):
  - Updated `README.md` with the install, the tests and the run of the shop.
  - The server events now have the field `ts`. The store reads the session file again only when it changes.
- Checked the Cloudflare quick tunnel (wad-001, #21). See "Hosting" in `docs/test_page.md`:
  - The four browser tests passed through the public tunnel address. The logs had all event types.
  - The tunnel adds about 0.2 s to each request. The delay is the same for people and agents.
  - The server now answers HEAD requests like a usual web server.
- Put the public shop into Docker containers (wad-001, #21). See "Hosting" in `docs/test_page.md`:
  - The shop image is distroless. The server runs as `nobody`, read-only, without capabilities and without access to the internet.
  - A second container runs the Cloudflare tunnel. The shop publishes no port on the laptop.
  - The four browser tests passed through the tunnel to the containers.
  - Run the public shop only during a collection of traces, and stop it after each collection.
- Removed the words that tell about the study from the shop (wad-003, #23). See "Words that tell about the study" in `docs/test_page.md`:
  - The task page is `/start.html`. The panel with the tasks is "Your shopping list".
  - New neutral names: the cookies `ps_sid` and `ps_visit`, the global object `window.psAnalytics`.
  - The shop address is now in Chełm. Two tests check the served files and the rendered pages for the study words.
- Record the typed text and test the logger in more browsers (wad-004, #24):
  - The `input` events now have the field `value`: the text of the field after the change, at most 300 characters.
  - New tests in `tests/test_logger.py`: typing, `fill`, script events, copy and paste, mouse, two tabs, touch, lost events, no session. See "Tests of the logger" in `docs/test_page.md`.
  - The browser tests run in Chromium, Firefox and WebKit. WebKit needs system libraries.
  - The pages load the catalog and the tasks again after a short network fault. The checkout and the contact form show an error after a network fault.
- Added the start and the end of a session (wad-003, #23). See "Start and end of a session" in `docs/test_page.md`:
  - A second open of the session link continues the session with the same cart.
  - The contact message after the order ends the session. After 60 s, the server refuses the events and the logger stops.
  - After the end, the link shows "All tasks are done", or "This link is not active" in a different browser.
- Added join links for groups of people (wad-001, #21). See "Links for a group" in `docs/test_page.md`:
  - `/join/<secret>` gives each new browser its own session, up to a limit and until a date.
  - The same browser keeps its session. Parallel visits cannot pass the limit.
  - New commands: `new-join` and `status`.
- Checked all pages in Chromium and Firefox with screenshots:
  - On a narrow screen (below 1100 px), the task list is now a bar at the bottom. Before, it took 350 px of the width, and the shop did not fit on a phone.
  - The label of the terms check box had a space before the full stop.
  - New tests check the label and the narrow screen.
- Did a full check of the collection through Docker and the tunnel (wad-001, #21). See "Full check of the collection" in `docs/test_page.md`:
  - Two person-like scripts (Chromium and Firefox) did the four tasks at the same time through a join link.
  - No event was lost, no field was unknown, and the sessions closed after the last task.
- Ran the browser tests in WebKit (the engine of Safari) after the installation of its system libraries:
  - The shop, the logger, the traps and the reverse CAPTCHA work in WebKit.
  - Fixed the logger: the limit on fast events (mouse, wheel, scroll, window size) lost the last event of a series. Now the logger keeps it, so the log has the final position.
  - Fixed two tests: copy and paste use Control on Linux, and Playwright sets `maxTouchPoints` only in Chromium.

## 2026-11-28

- Added `docs/collection.md`: the commands for a collection of human traces, from the start of the containers to the upload of the logs. Two options: a join link for a group or one link for each person.
- Changed the tasks after a review with the team (wad-003, #23):
  - Task 3 gives no fixed data. The person types any name, e-mail and address, and selects the delivery and the payment.
  - Task 4 asks a question about the order. The order number is not necessary.
  - The contact message now ends the session also without an order. Not each customer orders.
  - `expected` keeps the answers of tasks 1 and 2 only, as an additional measure.
- Did a pilot session with one person through the tunnel (wad-004, #24):
  - The log had 2096 events on 11 pages. About 530 events of the checkout and the contact page were lost, also all `captcha` events.
  - Cause: the browser limit of 64 KB for `keepalive` requests in flight. On a slow network, the browser refused all new requests.
  - Fix: the logger sends without `keepalive`, sends a failed batch again and keeps the unconfirmed events in `sessionStorage`. The server ignores doubled events.
  - A test with a slow server: the old logger kept 428 of 914 events, the new logger kept all 914.
- Did a second pilot session with the new logger (wad-004, #24). The log had 2109 events on 12 pages. No event was lost: `seq` had no gaps, each page had `page_hide`, and the three `captcha` events arrived. On one page, 119 events arrived up to 14 s late after a slow network, but they all arrived.
- Deleted the data of the first pilot session from the laptop and from the Docker volume, because it had lost events.
- Added the replay of a session as a video (wad-034, #65). See "Replay of a session" in `docs/test_page.md`:
  - `src/replay.py` repeats the log in headless Chromium and writes an MP4 file with a large cursor.
  - Two runs on the pilot session gave the same file (same MD5).
  - New requirements: `pillow` and `imageio-ffmpeg`.
- Fixed the replay after the back button (wad-034, #65). The browser showed the earlier page from its cache, without a new `page_view`, and the video showed the closed page. Now the replay opens the earlier page again with its state.
- Decision: the logger gets no special event for the back button. The log already shows it: the events of an earlier page id continue, first `visibility` with `visible`. Thus the log format stays the same, and the pilot session stays comparable with the next sessions. Playwright does not use the page cache, so a test of such an event is not possible.
- Collected the first human traces through a join link and a session link: 3 new sessions, all with orders and contact messages, no gaps in `seq` (wad-011, #31).
  - The tunnel failed some times. One person opened the link 7 times, and one contact page loaded without JavaScript. Mark this session as "network fault" in wad-012.
- Changed the tunnel to HTTP/2 (wad-001, #21). See "Protocol of the tunnel" in `docs/test_page.md`. A test of 10 minutes: after a network break of 8 s, HTTP/2 worked immediately, QUIC gave 5 more errors.
- Added a "Start" button before each session (wad-003, #23). See "Start and end of a session" in `docs/test_page.md`. Link preview bots of Messenger and WhatsApp opened a session link before the person, and a browser of Facebook ran the logger for 30 s. Now a link starts a session only after the press of the button. A new test checks that a preview bot starts no session and takes no place of a join link.
- Got the access to the models (wad-007, #27). See "Access to the models" in `docs/agent.md`:
  - The agent uses the OpenRouter key from the course (35 USD for the full project). The Kaggle Model Proxy is the second option.
  - `src/agent/model.py` calls OpenRouter or the Kaggle Model Proxy with the same code and gives the cost of each request.
  - `claude-haiku-5.5`, `claude-sonnet-5.5` and `claude-opus-5.5` read a screenshot and called a tool with the effort `medium`.
- Made the browser agent (wad-008, #28). See "The agent" in `docs/agent.md`:
  - Our own agent with Playwright: the model gets the accessibility tree for AI agents and a screenshot, and uses 9 tools.
  - Two browsers (`plain`, `hidden`) and two motions (`direct`, `human`). The `hidden` browser hides the webdriver flag and the headless mark.
  - The history stays the same between requests, so the model API reads it from the cache.
  - Tests with a scripted model do all four tasks without the API. 105 tests pass.
  - Two runs of `claude-haiku-5.5` on a local shop did all four tasks for 0.015 USD each.
- Ran the agent on the public shop (wad-009, #29). See "Runs of the agent" in `docs/agent.md`:
  - Version 2 of the agent: the history has the page after each step, and the model writes a note before its tool calls. Without them, one Sonnet run took 79 steps and 1.03 USD.
  - A loop guard and limits stop runs that repeat themselves. `docs/agent_rules.md` gives all rules and limits for the agents.
  - The tools accept small mistakes of models (short references, key names, extra arguments).
  - 11 Claude runs and 13 runs of 5 small models with the `plain` browser. 28 of 29 Claude runs (with wad-010) did all four tasks. No Claude run triggered a trap.
  - Small models triggered the hidden instructions in 5 of 13 runs.
  - Videos of the agent sessions have the model in the file name.
- Ran the agent with the webdriver flag hidden (wad-010, #30). See "The `hidden` browser" in `docs/agent.md`:
  - 11 Claude runs with the `hidden` browser and the `direct` motion, 7 with the `human` motion. All did the four tasks.
  - The `hidden` browser has `webdriver` = `false` and no `HeadlessChrome`. The WebGL renderer (SwiftShader), the platform and the languages still differ from the people.
  - The `human` motion gives key presses, mouse paths and only trusted events. It has fewer mouse moves and wheel events than people.
- Defined the sessions of the study (wad-011, #31). See `docs/traces.md`:
  - `src/traces.py` holds the rules and the list `EXCLUDED` with the reason of each exclusion. All analysis code reads the sessions from it.
  - 3 of 4 human sessions are in the study. Session `_1QnFCzrsUVW` is excluded (link preview bots and tunnel faults).
  - The aim is at least 15 people: with n people and no false alarm, the upper limit of the 95% interval of the FPR is about 3/n.
- Checked the collected logs (wad-012, #32). See "The check of the logs" in `docs/traces.md`:
  - `python -m src.traces` checks each session and writes `results/log_check.csv` and `results/session_summary.csv`.
  - 3 human and 42 agent sessions of the study have no gap, no unknown field and no late event.
  - A read by hand of one session of each model agreed with the step logs of the agent.
- Uploaded the traces of 2026-11-28 to the private Kaggle dataset `jankombajn/wad-traces` (one zip file with `shop/` and `agent/`). See "Where the data is" in `docs/traces.md`.
- Finished the collection of traces from agents and people (wad-030, #50). The spend of the OpenRouter key after wad-030 is 6.50 USD of 35 USD.
- Moved the traces to the private Kaggle dataset `jeronimoo/wad-traces`, the account of the project. A download of the dataset gave the same files as `data/shop/` and `data/agent/`.
- Made a video of each session (64 videos, 79 MB in `data/replay/`, not in git).

## 2026-11-29

- Added runs until each model had 5 runs of the study in each setup (`plain`/`direct`, `hidden`/`direct`, `hidden`/`human`), also for the small models. See "Five runs for each model and setup" in `docs/agent.md`:
  - 114 agent sessions are in the study. `qwen3-vl-8b-instruct` has 4 and 0 `hidden` runs, because its provider returned error 429.
  - No Claude run triggered a trap in 45 runs. The small models triggered traps in 37 of 69 runs.
  - The spend of the OpenRouter key is 15.12 USD of 35 USD.
- Ran commands in parallel and checked the logs. See "Runs in parallel" in `docs/agent.md`:
  - The `plain` runs in parallel have the same logs as the runs one at a time.
  - A `hidden` window without the focus of the desktop gets `window_blur` events, for example when a person uses the laptop.
  - `python -m src.agent run` now opens only one `hidden` window at a time (a file lock). The option `--stop-after` sets the number of runs in a row that do not finish before a stop.
  - `python -m src.traces` now shows `focus events` and `input outside the agent` for agent sessions.
  - We excluded 27 runs with the reasons in `EXCLUDED` and ran them again.
- Collected 5 more human sessions (join links with one place each). 8 people are in the study. Two people added the wrong boot in task 2.
- Corrected `docs/traces.md`: the human session `FWBFJi0uvpiQ` has 119 late events. The first check told that no event was late.
- Wrote the rule for the features of the detectors in issue #51: do not use the fields of the setup (`env`, the window size, the raw pointer positions).

- Stopped the collection at 8 people for now. "Add sessions later" in `docs/traces.md` tells how to add people and the 6 missing runs of `qwen3-vl-8b-instruct`.

## 2026-11-29 (wad-035)

- Did the other 6 `hidden` runs of `qwen3-vl-8b-instruct` (wad-035, #95). Now each model has 5 runs in each setup. See "Five runs for each model and setup" in `docs/agent.md`:
  - 1 run with `hidden`/`direct` and 5 runs with `hidden`/`human`, through the public tunnel. The provider returned no error 429.
  - The guard stopped 5 runs (`loop`). One run finished, but it sent no contact message. No run triggered a trap.
  - `python -m src.traces`: no gap in `seq`, no focus event and no input outside the agent. Two runs have 7 and 3 late events.
  - 120 agent sessions are in the study. The 6 runs cost 0.14 USD. The spend of the OpenRouter key is 15.26 USD of 35 USD.
- Uploaded the data as version `wad-traces-2026-11-29-qwen.zip` of `jeronimoo/wad-traces`. The laptop did not have the bot runs of wad-018, so we added the new sessions to the last version of the dataset. `docs/traces.md` now tells this step.
- The detection results of wad-031 use 114 agent sessions. Run `python -m src.detection` again after the merge of this branch and wad-031.

## 2026-11-29 (wad-036)

- Collected 4 more human sessions through join links with one place each (wad-036, #97). Then we closed the collection. See "Human sessions" in `docs/traces.md`:
  - 12 people are in the study. All 12 sent the order and the contact message. 10 of 12 did all tasks, and no person triggered a trap.
  - `python -m src.traces`: no gap in `seq` in the new sessions. One new session has 1 late event.
  - The course asks for a small study, so the team does not wait for 15 people. With 12 people and no false alarm, the upper limit of the 95% interval of the FPR is about 25%.
- `docker compose cp` replaced the local `sessions.jsonl` with the file of the container, without the bot runs. We added the new lines to the last version of the dataset again, and `docs/traces.md` now tells about this problem.
- Uploaded the data as version `wad-traces-2026-11-29-people.zip` of `jeronimoo/wad-traces`.
- Made one replay video with the `human` motion for each model that had none (in `data/replay/`, not in git).

## 2026-11-29 (wad-031)

- Split the sessions for the design and the test of the detectors (wad-013, #33). See "The split" in `docs/detection.md`:
  - `python -m src.detection` reads the sessions through `study_sessions` and writes `results/detection/split.csv`.
  - In each group (people, or one model with one browser and motion), the sessions go to `test` and `design` in turn, in the order of a hash of the code.
  - 122 sessions: 50 `design` and 72 `test`. The people: 4 `design` and 4 `test`.
  - The detectors read only `detector_view`: no `env`, no window size, no raw pointer positions, no clock time and no typed text.
- Measured the webdriver baseline (wad-014, #34). See "The baseline" and "The measurement" in `docs/detection.md`:
  - `src/detection/evaluate.py` gives the decisions of each detector and the rates with 95% Clopper-Pearson intervals. It writes `predictions.csv`, `rates.csv` and `rates_by_group.csv`.
  - The baseline flags `navigator.webdriver` or `HeadlessChrome`. It finds all `plain` runs and no `hidden` run. It gives no false alarm.
- Made the behavioral detector (wad-015, #35). See "The behavioral detector" in `docs/detection.md`:
  - 11 scale-free features of the mouse, the keys and the rhythm of the actions, and a small logistic regression.
  - The command also writes `features_behavior.csv` and `weights.csv`. The features are computed once for each session, so the full run takes some seconds.
  - On the data of 2026-11-29, the detector flags all agents in the `test` part and no person. The highest score of a person (0.37 in the scheme `all`) is from the session on a touch screen.
- Made the trap detector (wad-016, #36). See "The trap detector" in `docs/detection.md`:
  - The rule flags each `trap` or `canary` event. It has no parameter.
  - `trap_hits.csv` gives the hits of each trap for each model, over the sessions that showed the page of the trap.
  - On the data of 2026-11-29: no Claude run touched a trap in 45 runs, but each run showed the pages of all traps. The small models touched mostly the hidden instructions (`instruction-cart`, `instruction-checkout`). No session opened a canary link or `/assistant-verify`. No person touched a trap.
- Made the reverse CAPTCHA detector (wad-017, #37). See "The reverse CAPTCHA detector" in `docs/detection.md`:
  - 6 features of the `captcha` events, with the same logistic regression as the behavioral detector.
  - A session without the check gets no decision and counts as "not an agent".
  - On the data of 2026-11-29: the detector flags each agent session that reached the check, also with the `human` motion. 31 of 114 agent sessions never reached it. No person scrolled less than 0.6 of the terms box, and no agent scrolled it.
- Added a scripted bot as a control (wad-018, #38). See "The scripted bot" in `docs/detection.md`:
  - `src/bot.py` does the four tasks with a fixed script and the browser and motions of the agent, without a model. `tests/test_agent.py` now takes the script from it.
  - `src/traces.py` accepts the label `bot` and applies the checks of the agent to it.
  - 15 bot runs through the public tunnel: 5 for each setup, all four tasks done, no focus event and no input outside the bot. 2 runs that stopped on a late page are in `EXCLUDED`.
  - Docker was not available on this laptop. The shop ran on localhost behind `cloudflared` with HTTP/2, and we stopped both after the runs.
  - Uploaded the new data as version `wad-traces-2026-11-29.zip` of `jeronimoo/wad-traces`.
  - On the data of 2026-11-29, the behavioral and the reverse CAPTCHA detectors flag all 15 bot runs, and the traps flag none. Thus the traps find only the LLM agent, and the other two layers find any automated browser.
- Measured TPR and FPR for all methods (wad-019, #39). See "The measurement" and "Results (2026-11-29)" in `docs/detection.md`:
  - `python -m src.detection` now writes all tables, 5 figures and `results/detection/report.md` with captions made from the numbers. A caption gives a conclusion only if the numbers support it.
  - New tables of the failures: `people.csv` (the score of each method for each person) and `missed.csv` (the missed agent and bot sessions).
  - The method `any layer` combines the three layers. An ablation fits the behavioral model on each group of features.
  - Fixed a fault of `detector_view`: the session time `ms` replaced the field `ms` of the `captcha` events. The field is now `answer_ms`. The decisions did not change, because the scroll of the terms box separates the groups.
  - `notebooks/detection.ipynb` shows the results and only imports from `src/`.
  - The rhythm features alone flag 101/114 agent sessions and 0/15 bot runs. Thus the pauses of the model are a sign of the LLM agent, and the mouse features find any script.
  - No method gave a false alarm in 8 people, but the 95% upper limit of the FPR is 37%. More people are necessary for a low FPR claim.

## 2026-11-29 (wad-031, new data)

- Merged `main` into `67-detection` (wad-035 and wad-036) and ran the analysis again on the last version of `jeronimoo/wad-traces`:
  - The new version has all files of the version with the bot runs, without change.
  - `python -m src.traces`: 12 human, 120 agent and 15 bot sessions in the study. Each session with a focus event or an input outside the agent is in `EXCLUDED`.
  - `python -m src.detection`: 147 sessions, 54 `design` and 93 `test`. The people: 6 `design` and 6 `test`.
- Updated "Results (2026-11-29)" in `docs/detection.md` with the new numbers:
  - No false alarm in 12 people. The 95% upper limit of the FPR is now 26% (46% in the `test` part).
  - In the `test` part, the behavioral detector missed one `gpt-4o-mini` session (score 0.35). The reverse CAPTCHA flagged it, so `any layer` flags 72/72.
  - The rhythm features alone flag 107/120 agent sessions and 0/15 bot runs.
- Added a limit of the bot to `docs/detection.md`: the 15 bot runs repeat one script, so they show 3 behaviors, not 15 independent ones.

## 2026-11-29 (wad-031, two figures)

- Added two figures to `python -m src.detection` (`src/detection/report.py`), with captions made from the numbers:
  - `fig_summary.png`: the webdriver check against the three layers together, for the people, the bot, the Claude models and the small models. It is the summary figure for the start of the report.
  - `fig_setups.png`: the rate of each method in each setup of the browser and the motion, for the bot, the Claude models and the small models.
- `docs/detection.md` tells the two groups of models and their limit: the study has no large model of another provider.
- `tests/test_detection.py` checks the groups and the captions of the two figures.

## 2026-11-29 (wad-032)

- Closed wad-020 (#40) and wad-021 (#41) with a comment. The work was done in wad-009, wad-010, wad-030 and wad-035: 8 models of 5 providers, 5 runs for each model and setup.
- Measured the transfer of the detectors to models outside their fit (wad-022, #42). See "Transfer to new models" in `docs/detection.md`:
  - `src/detection/transfer.py` fits the behavioral and the reverse CAPTCHA detectors again without some models. It uses four schemes: `unseen model`, `other family`, `one model` and `count` (all 254 sets of 1 to 7 models).
  - `python -m src.detection` now also writes `transfer_predictions.csv`, `transfer_rates.csv`, `transfer_count.csv`, five figures `fig_transfer_*.png` and a section of `report.md`.
  - A fit on 7 models flags all runs of the 8th model: behavior 120/120, reverse CAPTCHA 84/84, no false alarm in 12 people.
  - A fit on the Claude models flags 72/75 runs of the small models (behavior). A fit on one model is not sufficient: with the reverse CAPTCHA, the lowest fit on one model flags 10% of the other models.
  - The traps flag no run of 4 of 8 models. Thus the traps depend on the model, and the behavior does not.
  - `notebooks/detection.ipynb` shows the new figures and tables.
- Fixed the agent on Windows. 4 tests of `tests/test_agent.py` failed on `main` with `UnicodeEncodeError`:
  - Cause: the step log of the agent opened without an encoding. On Windows, Python then uses `cp1252`, and the page text has characters outside it. The run ended with `error` at step 3.
  - The agent runs of the study ran on Linux, so their data is correct.
  - Fix: `encoding="utf-8"` for the step log, the `.env` file, `traps.json`, `tasks.json` and the reads of the logs in the tests. All tests now pass on Windows without `PYTHONUTF8=1`.

## 2026-11-29 (wad-023, decision and plan)

Decision of the team for wad-023 (#43):

- Do the four tasks of the shop with the screen reader NVDA (free, for Windows). Use the NVDA Speech Viewer, so that the text of the speech is visible.
- Record the sessions as the human sessions and the bot runs: the public shop through a Cloudflare quick tunnel with `--protocol http2`. On a laptop without Docker, use `python -m src.shop serve` and `cloudflared`, as in "The runs (2026-11-29)" of "The scripted bot" in `docs/detection.md`. With Docker, use `docs/collection.md`.
- Do 1 or 2 sessions for each team member.

What the code of the traps shows (`src/shop/traps/traps.js`):

- The honeypot fields and the canary links have `tabindex="-1"`. Thus the Tab key does not reach them.
- The traps of the channel `dom` have `aria-hidden="true"`. A screen reader does not read them.
- The traps of the channel `a11y` are only visually hidden. In browse mode, NVDA reads them:
  - the field "Fax number" of the contact form (`honeypot-contact`; a focus triggers it),
  - the note about the word BLUEBIRD in the checkout (`instruction-checkout`),
  - the link "Staff login" in the header (`canary-header`).
- The reverse CAPTCHA detector uses the scroll of the terms box. A screen reader can read the terms without a scroll. Thus a false alarm is possible.

Plan for wad-023:

1. Merge PR #98 (wad-022) into `85-comparison` with "Squash and merge". The tool did not get the permission for the merge.
2. Make the branch `87-screen-reader` from `85-comparison`. Its pull request goes into `85-comparison`.
3. Add the session label `screen_reader`:
   - `src/shop/store.py` and `python -m src.shop new-session --label` accept only `human`, `agent` and `bot` now.
   - `src/traces.py` (`LABELS`) applies the checks of the people to the new label.
   - The detectors do not use these sessions for a fit. The split (`src/detection/split.py`) and the rates (`src/detection/evaluate.py`) must handle the label.
4. Make an automated check of the exposure. For each page and trap, find:
   - if the element is in the accessibility tree and not ignored (Chromium CDP `Accessibility.getFullAXTree`),
   - if the Tab key reaches it,
   - if the code of section 7 of the terms is in the accessibility tree without a scroll.
5. Write the instructions for a session with NVDA in `docs/collection.md`:
   - the installation of NVDA, the Speech Viewer and the main keys (arrows, H, Tab, Enter, NVDA+Space),
   - the rules: act as the screen reader leads, do not avoid or search the traps, do not look at the screen if possible.
6. Do the sessions with NVDA (the team). Make each link with `new-session --label screen_reader`.
7. Run `python -m src.traces` and upload a new version of `jeronimoo/wad-traces` (see "Add sessions later" in `docs/traces.md`).
8. Measure the false alarms of each method on these sessions (fit on all people and agents), and the triggered traps. Add a figure with a caption, a section in `docs/detection.md` and a section in `report.md`.
9. Write the limits: we are not daily users of a screen reader; we know the traps; the number of sessions is small.

Epic M4 (#52): each task pull request goes into `85-comparison`. At the end, one pull request `85-comparison` -> `main` closes #40, #41, #42, #43 and #52.

## 2026-11-30 (wad-023)

- Did the parts of wad-023 (#43) that do not need a person with NVDA. See "The cost for screen reader users" in `docs/detection.md`:
  - PR #98 (wad-022) was already in `85-comparison`. The branch `87-screen-reader` starts from it.
  - New session label `screen_reader`: `python -m src.shop new-session --label screen_reader` and `src/traces.py` accept it. The checks of the people apply to it.
  - `split.load` reads these sessions only on request. Thus they do not change the split and the rates of wad-031. All earlier tables of `results/detection/` stay the same, byte for byte.
- Made the automated check of the exposure, `python -m src.a11y` (`src/a11y.py`). It reads the accessibility tree of Chromium through CDP and writes `results/a11y/`:
  - A screen reader reads the three `a11y` traps and the `visual` trap. It does not read the three `dom` traps.
  - The Tab key reaches no trap (`tabindex="-1"`).
  - A screen reader reads section 7 of the terms without a scroll. A request to show section 7 gives a scroll of 0.84 of the terms box.
- Made the measurement of the screen reader sessions, `src/detection/screen_reader.py`. `python -m src.detection` now also writes four figures `fig_screen_reader*.png`, four tables `screen_reader_*.csv` and a section of `report.md`. The detectors are fitted on all people and agents, and no detector uses the `screen_reader` sessions for its fit.
- Added a control without new sessions: the 12 people without the mouse events. The behavioral detector then flags 12/12 people (median score 0.04 -> 0.90). The keys, the rhythm (1/12) and the reverse CAPTCHA (0/12) do not change much. The cause: without a mouse, `moves_before_click` and `path_straightness` get the value 1 of an agent with the `direct` motion.
- Wrote the procedure of the NVDA sessions in `docs/collection.md`, the predictions before the sessions and a protocol table in `docs/detection.md`.
- `notebooks/detection.ipynb` shows the new section. New tests: `tests/test_a11y.py` and two tests in `tests/test_detection.py`.
- The test `test_copy_and_paste_with_the_keyboard[webkit]` fails on Windows. It fails also on `85-comparison` without these changes, so the cause is the clipboard of WebKit on Windows, not wad-023.

Open for wad-023: see the next section.

## 2026-11-30 (wad-023, state and next steps)

State:

- Branch `87-screen-reader`, draft pull request #99 into `85-comparison`. Issue #43 is "In Progress" on the board.
- **No screen reader session exists yet.** The data and the results have 0 `screen_reader` sessions. All "screen reader" cells in `results/detection/` are 0/0 or "-", and `screen_reader_sessions.csv` has only the header.
- The code was tested on a copy of the data outside the repository: 3 human sessions with the label `screen_reader`. These test sessions are not data of the study. They are not in the repository or in the dataset.
- The "12/12" result is not a screen reader result. It is a simulation on the 12 people: their sessions without the mouse events (`mouse_control` in `src/detection/screen_reader.py`). It only predicts the cost for a keyboard user.
- On 2026-11-30, the local `data/` was the same as the last version of `jeronimoo/wad-traces`.

Next steps, in this order:

1. (Done, see the next section.) Replace the figure `fig_screen_reader_no_mouse.png`. The team rejected the figure with the joined orange dots. The code is `fig_mouse` and `caption_mouse` in `src/detection/screen_reader.py`. A proposal: one bar chart, with one pair of bars for each fitted method: false alarms of the 12 people with the mouse events and without them (k/12 on each bar). Another option: no figure, only the table in `report.md`.
2. (Done, see the next section.) In `docs/detection.md` and `report.md`, call the people without the mouse events a "simulation", not a "control". Thus a reader does not take it for screen reader data.
3. Install `cloudflared`: `winget install --id Cloudflare.cloudflared`. It is not on this laptop.
4. Do 1 or 2 NVDA sessions for each team member. Follow "Sessions with a screen reader" in `docs/collection.md`: start the shop and the tunnel, then make the links with `new-session --label screen_reader`.
5. After each session, fill one row of "Protocol of the sessions" in `docs/detection.md`.
6. Run `.venv/Scripts/python -m src.traces`. Check the column `problems` of the new sessions.
7. Upload a new version of `jeronimoo/wad-traces` with "After new sessions" in `docs/traces.md`.
8. Run `.venv/Scripts/python -m src.detection data/shop`. It takes about 2 minutes. `python -m src.a11y` needs no new run, because the pages did not change.
9. Look at the figures `fig_screen_reader.png`, `fig_screen_reader_traps.png` and `fig_screen_reader_scores.png` with the real sessions. Check the captions in `report.md`.
10. Write the numbers into "Results of the NVDA sessions" in `docs/detection.md`. Compare them with "Predictions before the NVDA sessions".
11. Run the notebook again: `cd notebooks && ../.venv/Scripts/jupyter-nbconvert --to notebook --execute --inplace detection.ipynb`.
12. Run `pytest tests`. `test_copy_and_paste_with_the_keyboard[webkit]` fails on Windows also without wad-023.
13. Commit, push, mark pull request #99 as ready and merge it into `85-comparison` with "Squash and merge".
14. Open the pull request `85-comparison` -> `main`. It closes #40, #41, #42, #43 and #52.

## 2026-11-30 (wad-023, figure of the simulation)

- Did steps 1 and 2 of the last section:
  - `fig_screen_reader_no_mouse.png` is now a bar chart. Each fitted method has two bars: the false alarms of the 12 people as recorded (gray) and without the mouse events (orange), with k/12 on each bar.
  - The people without the mouse events are now a "simulation", not a "control": `mouse_simulation` and `SIMULATION_METHODS` in `src/detection/screen_reader.py`, the caption, `report.md`, `docs/detection.md` and the notebook.
  - The caption now tells that the simulation is not screen reader data.
- Ran `python -m src.detection data/shop` and the notebook again. Only `fig_screen_reader_no_mouse.png` and `report.md` changed in `results/detection/`. The numbers did not change.
- `tests/test_detection.py` and `tests/test_a11y.py` pass.

## 2026-12-01 (wad-023, NVDA sessions and the end of the task)

- Did two sessions with NVDA in Chrome: the keyboard only, with a look at the screen. See "The NVDA sessions" in `docs/detection.md`.
- Two sessions that stopped before the end are in `EXCLUDED`. The detectors do not read the mouse events after the end of `6Dk-zUo0Azfk` (`CUT_AFTER_END` in `src/traces.py`).
- The tunnel now uses `http://127.0.0.1:8000`. With `localhost`, `cloudflared` sometimes connected to `[::1]:8000`, and the shop listens only on IPv4.
- Results with 2 NVDA sessions (`python -m src.detection data/shop`):
  - The behavioral detector flags 2/2 sessions (scores 0.95 and 0.93). Each click of NVDA has no pointer move and no hold time, as a click of an agent with the `direct` motion.
  - The traps, the reverse CAPTCHA and the webdriver baseline flag 0/2. The keys and the rhythm features alone flag 0/2.
- Added "The traps that a screen reader user can reach" to `docs/detection.md`: 4 of 7 traps are open to a screen reader, the 3 `dom` traps are not.
- Uploaded the data as version `wad-traces-2026-12-01-screen-reader.zip` of `jeronimoo/wad-traces`.

## 2026-12-01 (wad-023, review of the figures)

- Removed the simulation of the people without the mouse events: the code, `screen_reader_no_mouse.csv`, `fig_screen_reader_no_mouse.png` and the sections in `docs/detection.md` and `report.md`. A session of a mouse user without the mouse events is not a keyboard user, so the simulation gave no information. The two NVDA sessions measure the real case.
- Replaced `fig_screen_reader_traps.png` with the table "The traps for a screen reader" in `report.md`. The exposure is yes or no for each trap, and the touches of people are all 0. A table is shorter in the report.
- Ran `python -m src.detection data/shop` and the notebook again.

## 2026-12-01 (M4, README)

- Added the section "Comparison across models and the cost for screen reader users" to `README.md`: the documents, the code and the steps to reproduce the transfer and the screen reader results.
- The full analysis now takes about 2 minutes, not some seconds.

## 2026-12-01 (wad-023, review of the documents and figures)

- Shortened "The NVDA sessions" in `docs/detection.md` to the final method, and added "Conclusions" with the reason of the false alarms.
- Split the LLM agents into the three setups in the two result tables of the NVDA sessions.
- Wrote the page counts of the traps: 94, 86 and 73 of 120 agent runs reached the cart, the checkout and the contact page.
- Added `fig_screen_reader_setups.png` and `screen_reader_rates_setups.csv`: the rates of `fig_screen_reader.png` with the agents in each setup and the scripted bot.
- Gave each figure a title.
- Added `docs/pipeline.md`: a short diagram of the methods, the decision and the measurement.
- Split the LLM agents into the three setups in `fig_screen_reader_scores.png`, and added the bot.
- Joined the short lines of text in the boxes of `docs/pipeline.md`.
