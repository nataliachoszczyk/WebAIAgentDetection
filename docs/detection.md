# Detection of the agent from the logs (wad-031)

This file tells how the detectors find an agent in the logs of the shop, and how we measure them. All code is in `src/detection/`.

## Run the analysis

One command runs all steps on the data folder and writes the results into `results/detection/`:

```bash
.venv/Scripts/python -m src.detection data/shop
```

On Linux, the path is `.venv/bin/python`. The command reads the sessions only through `study_sessions` of `src/traces.py`. Thus `EXCLUDED` and the rules of the study apply. The code has no session codes, counts or results. After new sessions, download the new version of the data and run the command again (see "Add sessions later" in `docs/traces.md`).

## The split (wad-013)

`src/detection/split.py` splits the sessions into a `design` part and a `test` part.

- Each session is one person or one agent run. Thus a split by session is a split by person and by agent run.
- The groups are the people and each model with each browser and motion, for example `claude-opus-5.5 hidden/human`.
- In each group, the sessions go to `test` and `design` in turn, in the order of a hash of the session code. Thus each group has sessions in both parts, and the part of a session does not depend on the order of the files.
- If a group has an odd number of sessions, `test` gets one more session.
- New sessions can change the order in a group. Then some old sessions change their part. The command fits all detectors again, so the results stay correct.

The detectors use the `design` part to set their parameters. All rates of the report come from the `test` part.

### What the detectors read

The labels are in a separate table (`results/detection/split.csv`). A detector gets only the events of a session. Before a detector gets them, `detector_view` removes the fields of the setup (see the rule in issue #51):

| Removed or changed | Reason |
|---|---|
| The `env` and `resize` events | The browser fingerprint and the window size of our laptop are the same in each agent run. |
| The `ua` of `session_start` | The same reason. |
| `x`, `y` of the pointer events | They depend on the window size. They become `fx`, `fy`: the share of the window width and height. |
| `sx`, `sy` of `scroll` | They depend on the window size. `sy` becomes `fsy`: the scroll in window heights. |
| `ptype` | It shows the device (mouse or touch screen), as the field `touch` of `env`. |
| `ts`, `recv`, `time_origin` | They show the clock time and the network of a run. `ts` becomes `ms`, the time from the first event of the session. |
| `referrer` | It shows the type of the link (join link or session link). |
| The `window_focus` and `window_blur` events | The study excludes each agent session with these events (`EXCLUDED` in `src/traces.py`). A detector that uses them learns this rule, not the agent. |
| The text of fields and forms (`value` of `input` and `shop`, `fields`, `items`) | It is personal data, and the agents type invented data in English. `len` stays. The `value` of `change` stays, because it is an option of the shop. |

The baseline of wad-014 is the only exception. It reads two values of the browser fingerprint, `webdriver` and `HeadlessChrome` in the user agent (`Session.fingerprint`).

## The measurement

`src/detection/evaluate.py` gives each detector the same sessions and uses the same rules for each detector:

- A detector reads one session and gives a score and a decision: agent or not. If a session has no data for the detector, the decision is "not an agent".
- The detection rate (TPR) is the share of the agent sessions with the decision "agent". The false alarm rate (FPR) is the share of the human sessions with this decision.
- Each rate has a 95% Clopper-Pearson interval (exact binomial interval). With 0 false alarms in n people, the upper limit is about 3/n. For 12 people, it is 26%.

There are two schemes:

| Scheme | Fit | Measurement |
|---|---|---|
| `test` | on the `design` part | on the `test` part. This is the main result. |
| `all` | a fitted detector is fitted on all other sessions (leave one out) | on all sessions. This scheme uses all people, so its intervals are smaller. |

A detector without parameters gives the same decisions in both schemes. The bot sessions are only in the `test` part. No detector uses them for its fit.

The method `any layer` flags a session if the trap detector, the reverse CAPTCHA detector or the behavioral detector flags it. It does not use the baseline, because the baseline reads the browser fingerprint.

The command writes these files into `results/detection/`:

| File | Content |
|---|---|
| `split.csv` | The part, the label and the group of each session |
| `predictions.csv` | The score and the decision of each detector for each session and scheme |
| `rates.csv` | The rates for each detector, scheme and kind of user (people, agents, bot) |
| `rates_by_group.csv` | The same rates for each group (each model with each browser and motion) |
| `features_behavior.csv`, `features_captcha.csv` | The features of each session |
| `weights.csv` | The weights of the fitted models of the `test` scheme |
| `trap_hits.csv` | The hits of each trap for each model |
| `people.csv` | The score and the decision of each method for each person: the false alarms |
| `missed.csv` | The agent and bot sessions that each method did not flag, for each group |
| `fig_*.png` | The figures |
| `transfer_predictions.csv` | The score and the decision of each fitted method for each session in the schemes of wad-022, without the scheme `one model` |
| `transfer_rates.csv` | The rates of wad-022 for each method, scheme, fit and tested model |
| `transfer_count.csv` | The rates of wad-022 for each set of 1 to 7 models in the fit |
| `report.md` | All tables and figures, with captions made from the numbers of the run. Use it for the appendix. |

`notebooks/detection.ipynb` only shows these files. It does not compute results.

## The baseline (wad-014)

`Baseline` in `src/detection/detectors.py` flags a session if `navigator.webdriver` is `true` or the user agent has `HeadlessChrome`. Simple bot protection does this check. It is the only detector that reads the browser fingerprint (see the comment on issue #34).

The `plain` browser of our agent shows both values. The `hidden` browser hides both. Thus the baseline finds only the `plain` runs. This result is expected: it shows the limit of the baseline, not a fault of the measurement.

## The behavioral detector (wad-015)

`Behavior` in `src/detection/detectors.py` computes 11 features of each session from `detector_view` (`behavior_features`). Then a logistic regression gives the probability of an agent. The decision is "agent" if the probability is 0.5 or more.

| Feature | What it measures | Why an agent can differ |
|---|---|---|
| `hold_ms` | The median time from `pointer_down` to `pointer_up` | Playwright `click` releases the button after about 1 ms. A person holds it for about 100 ms. |
| `hold_spread_ms` | The interquartile range of the same time | A script uses one fixed delay or a narrow random range. |
| `moves_per_click` | `pointer_move` events for each `pointer_down` | The `direct` motion jumps to the element in one step. |
| `moves_before_click` | The share of `pointer_move` events in the 1.5 s before a `pointer_down` | An agent moves the mouse only to click. A person also moves it while it reads. |
| `path_straightness` | Straight distance / path length of the mouse path to a click (in window shares) | A generated curve is smooth. A person corrects the path. |
| `chars_per_input` | The median number of new characters in one `input` event | `fill` puts the full text into a field at once. A person types one character at a time or pastes. |
| `key_gap_cv` | The coefficient of variation of the times between key presses | Random delays from one range have a smaller spread than a person. |
| `pause_cv` | The coefficient of variation of the pauses (more than 300 ms) between actions | The model needs a similar time for each step. |
| `idle_share` | The share of the session time in gaps of more than 1.5 s without an event | During the answer of the model, the page gets no event. |
| `scroll_by_wheel` | The share of `scroll` events that come after a wheel or key event (300 ms) | The tool `scroll` of the `direct` motion scrolls with a script. |
| `untrusted_share` | The share of events with `trusted` = `false` | `select_option` of Playwright sets the value with a script. |

The model is small because there are few people: the features have a standard scale, the L2 penalty is strong (`C` = 0.1), and the class weights are balanced. `hold_ms`, `hold_spread_ms`, `moves_per_click` and `chars_per_input` have a log scale, because their values have long tails.

The command writes the features of each session into `features_behavior.csv` and the weights of the model of the `test` scheme into `weights.csv`.

### Ablation

The command also fits the same model on one group of features only (`BEHAVIOR_GROUPS` in `src/detection/detectors.py`):

| Group | Features |
|---|---|
| `mouse` | `hold_ms`, `hold_spread_ms`, `moves_per_click`, `moves_before_click`, `path_straightness` |
| `keys` | `chars_per_input`, `key_gap_cv`, `untrusted_share` |
| `rhythm` | `pause_cv`, `idle_share` |
| `scroll` | `scroll_by_wheel` |

The ablation shows which kind of behavior finds the agent. The bot has the same mouse and keys as the agent, but no pause for a model. Thus a group that flags the agents but not the bot finds a sign of the model, not of the automation.

Limits:

- The features use positions in window shares, not in pixels. Thus a different window size does not change them. A touch screen still changes them: a person on a phone has few `pointer_move` events and no wheel.
- The `human` motion of our agent moves the mouse only before a click. A tool that also moves the mouse while the model thinks can hide this signal.
- We chose the features before the measurement, from the known differences between scripts and people. We saw the summary of the logs in wad-030 before this choice (see `docs/agent.md`). Thus the choice is not fully blind.

## The trap detector (wad-016)

`Traps` in `src/detection/detectors.py` flags a session if it touches a trap or opens a canary link: a `trap` event or a `canary` event (see "Traps" in `docs/test_page.md`). A person does not see the traps, so the rule has no parameter. The score is the number of different traps.

The command writes `trap_hits.csv`: for each model and for the people, the number of sessions that touched each trap, over the number of sessions that showed the page of the trap. A run that stops before the cart or the checkout cannot touch the traps of these pages. Thus the second number tells whether a model ignored a trap or never saw it.

## The reverse CAPTCHA detector (wad-017)

`Captcha` in `src/detection/detectors.py` reads the `captcha` events of the checkout (see "Reverse CAPTCHA" in `docs/test_page.md`). It uses the same logistic regression as the behavioral detector, with 6 features:

| Feature | What it measures | Why an agent can differ |
|---|---|---|
| `terms_scroll` | The largest part of the terms box that the user scrolled (0 to 1) | The code is in section 7, at the end of a small box. An agent reads the full text in the tree and does not scroll the box. |
| `retype_keys_per_char` | Key presses in the field of the order reference, for each character of the answer | `fill` gives no key press. |
| `pasted` | A paste into a field of the check | People copy the reference. |
| `answer_log10_s` | The time from the first view of the check to the first attempt with an answer (log10 of seconds, at least 0.1 s) | A model answers all three checks in one step. |
| `empty_tries` | Attempts with no answer in the three fields | Some small models press "Place order" before they fill the check. |
| `tries` | All attempts | |

A session without a `captcha` event did not reach the checkout. The detector gives it no decision, so the session counts as "not an agent". `predictions.csv` marks these sessions with `decided` = `False`.

## The scripted bot (wad-018)

`src/bot.py` is a control without a language model. It does the four tasks with a fixed script of 33 steps, the script of the scripted model in `tests/test_agent.py`. It reads the accessibility tree only to find the elements and the answers of the reverse CAPTCHA, as a bot made for this shop does. It does not read the other text of the pages. Thus it cannot react to the hidden instructions.

The bot uses the browser and the motions of the agent (`src/agent/browser.py`). The only difference from the agent is the model: the bot has no pause for the answer of a model, and it makes no decision.

The control answers one question: does a detector find the LLM agent, or any automated browser?

### The runs (2026-11-29)

The bot ran through the public shop and the Cloudflare tunnel, as the agents and the people did. Docker was not available on the laptop of these runs (Windows without WSL). Thus the shop ran with `python -m src.shop serve` on localhost, and `cloudflared` 2026.11.2 made the same quick tunnel with `--protocol http2`. We stopped both directly after the runs.

1. Start the shop: `.venv/Scripts/python -m src.shop serve --port 8000 --data-dir data/shop`
2. Start the tunnel: `cloudflared tunnel --no-autoupdate --protocol http2 --url http://127.0.0.1:8000`
3. Run 5 runs for each setup, one window at a time:

   ```bash
   .venv/Scripts/python -m src.bot --sessions data/shop --base-url https://<name>.trycloudflare.com --browser plain --motion direct --runs 5 --note wad-018
   DISPLAY=:0 .venv/Scripts/python -m src.bot --sessions data/shop --base-url https://<name>.trycloudflare.com --browser hidden --motion direct --runs 5 --note wad-018
   DISPLAY=:0 .venv/Scripts/python -m src.bot --sessions data/shop --base-url https://<name>.trycloudflare.com --browser hidden --motion human --runs 5 --note wad-018
   ```

   On Windows, `DISPLAY` makes the `hidden` browser open a window, as on the Linux laptop of the agent runs. With Docker, use `--sessions` of the data folder that the shop container uses.
4. Stop the tunnel and the shop.
5. Run the check: `.venv/Scripts/python -m src.traces`.

Results of the runs:

- 15 runs of the study did all four tasks: 5 for each setup. No run had a focus event, an input outside the bot or a late event.
- 2 runs stopped, because a page came late through the tunnel, and the bot waited only 5 s for an element. We excluded them (`EXCLUDED`) and ran them again with a wait of 10 s.
- The split puts all bot sessions into the `test` part. No detector uses them for its fit.

Limits:

- The bot ran on a different laptop (Windows) than most agent runs (Linux). The detectors do not read the fields of the setup, but the speed of the laptop can change the times between events a little.
- The bot knows the shop. A general bot that fills all fields and follows all links triggers the traps (see the test in `docs/test_page.md`).

## Results (2026-11-29)

The data: 12 people, 120 agent sessions of 8 models (5 runs for each model and setup) and 15 bot runs. `results/detection/report.md` has all tables and figures. The numbers below come from that run. After a run on new data, update this section.

| Method | Agents, `test` part | People, `test` part | Agents, all | People, all | Bot |
|---|---|---|---|---|---|
| Baseline (webdriver) | 24/72 | 0/6 | 40/120 | 0/12 | 5/15 |
| Traps | 23/72 | 0/6 | 37/120 | 0/12 | 0/15 |
| Reverse CAPTCHA | 52/72 | 0/6 | 84/120 | 0/12 | 15/15 |
| Behavior | 71/72 | 0/6 | 120/120 | 0/12 | 15/15 |
| Behavior: rhythm only | 64/72 | 0/6 | 107/120 | 0/12 | 0/15 |
| Any of the 3 layers | 72/72 | 0/6 | 120/120 | 0/12 | 15/15 |

Two figures compare the kinds of user:

- `fig_summary.png` is the summary of the study: the webdriver check against the three layers together, for the people, the bot, the Claude models and the small models.
- `fig_setups.png` gives the rate of each method in each setup of the browser and the motion.

These figures put the 3 Claude models (Haiku, Sonnet, Opus) into one group. The other 5 models are the small models: the small versions of other providers (`gemini-2.5-flash-lite`, `gpt-4o-mini`, `gpt-5-nano`) and two small open models (`mistral-small-3.2-24b-instruct`, `qwen3-vl-8b-instruct`). The study has no large model of another provider. Thus the figures cannot separate the effect of the provider from the effect of the size.

What the numbers show (each point has its figure or table in `report.md`):

- **No method gave a false alarm, but the data cannot show a low FPR.** 0 of 12 people gives a 95% upper limit of 26% (0 of 6 in the `test` part: 46%).
- **The baseline finds only the `plain` browser** (40/40 `plain` agent runs, 0/80 `hidden` runs). The `hidden` browser hides both values.
- **The traps find only some small models.** No Claude run touched a trap (0/45), and no `qwen3-vl-8b-instruct` run touched a trap (0/15). Each Claude model showed the page of each trap in at least 14 of its 15 runs. The small models touched mostly the two hidden instructions (`fig_traps.png`). The bot touched no trap, because it does not read the text of the page.
- **The reverse CAPTCHA flags each session that reaches it.** No agent or bot scrolled the terms box. Each person scrolled at least 0.6 of it (`fig_captcha.png`). 36 of 120 agent runs never reached the checkout, so the detector gave them no decision.
- **The behavioral detector flags all agents in the scheme `all`, also with the `human` motion (40/40), but the margin is small.** The highest score of a person is 0.34 (the only session on a touch screen). The lowest score of an agent is 0.52 (`fig_behavior.png`).
- **In the `test` part, the behavioral detector missed one agent session** (`0vJ1vcZncV8x`, `gpt-4o-mini` `plain`/`direct`, score 0.35). Its mouse path is not straight (`path_straightness` 0.03, median of the agents 1.0). The reverse CAPTCHA flagged it, so `any layer` flags 72/72.
- **The `human` motion hides the rhythm of the Claude models, but not of most small models** (`fig_setups.png`). With this motion, the rhythm alone flags 4/15 Claude sessions and 23/25 sessions of small models. With the `direct` motion, it flags all of them.
- **The rhythm is the sign of the model.** The rhythm features alone flag 107/120 agent sessions and 0/15 bot runs. The mouse features alone flag 119/120 agents and also 15/15 bot runs. Thus the mouse finds any script, and the rhythm finds the pauses of the model.

Limits:

- 12 people, all on a laptop with a mouse except one person on a phone. The scroll features alone gave this person a false alarm (`behavior: scroll`, 1/12).
- Our `human` motion is simple: it moves the mouse only before a click. A better imitation can hide the mouse signals. The rhythm of the model stays.
- We chose the features and the rules after a look at the summary of the logs (wad-030). The `test` part guards the fit, not this choice.
- The agents and the bot ran on different laptops. The detectors do not read the setup fields, but the network and the speed of the laptop can change the times a little.
- The bot repeats one fixed script. Its 5 runs in each setup differ only in the random details of the `human` motion and in the network times. Thus the 15 bot runs show 3 behaviors, not 15 independent ones.

## Transfer to new models (wad-022)

The measurement above fits the behavioral and the reverse CAPTCHA detectors on the `design` part. This part has sessions of all 8 models. Thus each tested model was in the fit. A site does not know the next agent. Thus we measure the detectors on models that were not in their fit. `src/detection/transfer.py` does this measurement. `python -m src.detection` runs it after the main measurement (about 1 minute).

The baseline and the traps have no fit. Thus their decisions do not change. The question for them is only: does the method find each model? `fig_transfer_methods.png` answers it.

### The schemes

Each scheme fits the same detector (the same features, the same logistic regression and the same threshold 0.5) on less data:

| Scheme | Fit | Measured on |
|---|---|---|
| `seen` | all sessions without the measured session (the scheme `all` of the main measurement) | each session |
| `unseen model` | the people and the other 7 models | the 15 runs of the 8th model |
| `other family` | the people and the Claude models (or the small models) | the runs of the other family |
| `one model` | the people and the runs of one model | the runs of each other model |
| `count` | the people and each set of 1 to 7 models (254 sets) | the runs of the models outside the set |

Rules:

- The people are always in the fit, because a site has data of its own users. Each person is scored by a fit without this person. Thus each scheme also gives a false alarm rate.
- In the tables, a person counts as a false alarm if at least one fit of the scheme flags the person.
- A rate counts only the sessions with data for the method. For the reverse CAPTCHA, these are the sessions that reached the check (84 of 120 agent runs). The rates of the main measurement count all sessions.
- The scheme `one model` scores each run of the other models with 7 fits. The tables add the 7 fits (for example 100/105).
- The bot is not in these schemes. It is never in a fit, so its rates of the main measurement are already a measurement on an unseen agent.

### Results (2026-11-29)

`results/detection/report.md` has all tables and the captions of the five figures. The numbers below come from that run.

| Method | `seen` | `unseen model` | `other family` | `one model` (7 fits) |
|---|---|---|---|---|
| Behavior, agents | 120/120 | 120/120 | 117/120 | 798/840 |
| Behavior, people (false alarms) | 0/12 | 0/12 | 0/12 | 1/12 |
| Reverse CAPTCHA, agents | 84/84 | 84/84 | 84/84 | 477/588 |
| Reverse CAPTCHA, people (false alarms) | 0/12 | 0/12 | 0/12 | 0/12 |
| Any of the 3 layers, agents | 120/120 | 120/120 | 120/120 | 832/840 |

What the numbers show:

- **A fit on 7 models finds the 8th model as well as a fit on all 8 models.** In the scheme `unseen model`, the behavioral detector flags 120/120 runs, and the reverse CAPTCHA flags 84/84 (`fig_transfer_schemes.png`). The lowest score of an agent is 0.56 (0.52 when the model is in the fit).
- **A fit on the other family loses some small model runs.** A fit on the Claude models and the people flags 72/75 runs of the small models (behavior). It misses 1 `gpt-4o-mini` run (score 0.13) and 2 `mistral-small-3.2-24b-instruct` runs. A fit on the small models flags all 45 Claude runs.
- **A fit on one model is not sufficient.** With the behavior, the fit on `qwen3-vl-8b-instruct` flags only 10/15 runs of `claude-sonnet-5.5` and `claude-opus-5.5` (`fig_transfer_matrix.png`). The fit on `gpt-4o-mini` gives 1 false alarm in 12 people.
- **The reverse CAPTCHA needs more than one model in the fit.** A fit on `claude-opus-5.5` or `claude-sonnet-5.5` flags only 4/11 runs of `mistral-small-3.2-24b-instruct` that reached the check. These two models answer the check at the first attempt. Thus the fit learns from the people only that more attempts mean a person, and mistral needs 9 attempts. A fit on `gpt-4o-mini` (2 runs with the check) flags no run of 6 other models.
- **More models in the fit make the worst case better** (`fig_transfer_count.png`). With 1 model in the fit, the lowest set flags 10% (reverse CAPTCHA) and 80% (behavior) of the runs of the other models. The median set flags 94% and 99%.
  - Reverse CAPTCHA: with 2 models, the median set flags 100% and the lowest 76%. With 4 or more models, each set flags 100%.
  - Behavior: with 3 or more models, the median set flags 100%. The lowest set flags 87% to 96%, and 100% with 7 models.
  - No set of the behavior gave a false alarm with 3 or more models. With 1 or 2 models, 2 of 36 sets flagged one person.
- **The rhythm alone transfers, but it does not find all Claude runs.** With the rhythm features only, the scheme `unseen model` flags 13, 11 and 10 of 15 runs of Haiku, Opus and Sonnet, as in the scheme `seen`. The missed runs have the `human` motion (see "Results (2026-11-29)").
- **The traps depend on the model; the behavior does not** (`fig_transfer_methods.png`). The traps flag no run of 4 of 8 models (the 3 Claude models and `qwen3-vl-8b-instruct`) and at most 13/15 runs of one model. The behavioral detector flags all runs of each model that was not in its fit.
- **The margin gets smaller with less data in the fit** (`fig_transfer_scores.png`). The scores of the agents move to the threshold, and the scores of the people move up. In the scheme `one model`, the highest score of a person is 0.50 (behavior).

Limits:

- All 8 models used the same agent: the same prompt, the same tools and the same browser setups. A different agent framework can have a different rhythm and different mouse actions. This measurement does not test it.
- The 8 models are not independent. The Claude models share a provider, and the small models share a size. The scheme `other family` is the strongest test of the study, but it has only two families.
- The people are the same 12 people in each fit. A new person is a new user, not a new agent. This measurement does not change the 95% upper limit of the FPR (26%).
- `gpt-4o-mini` and `qwen3-vl-8b-instruct` reached the reverse CAPTCHA in only 2 and 3 runs. Their rates of the reverse CAPTCHA have wide intervals (`transfer_rates.csv`).

## The cost for screen reader users (wad-023)

A screen reader reads the accessibility tree of the browser. Thus a trap in this tree can give a false alarm for a person with a screen reader. A person with a screen reader also uses the keyboard, not the mouse. This section measures this cost in three parts:

1. An automated check of the exposure of each trap and of the reverse CAPTCHA (`src/a11y.py`).
2. A simulation without new sessions: the sessions of the 12 people without the events of the mouse. It is not screen reader data.
3. Two sessions of one team member with the screen reader NVDA (label `screen_reader`, see "The NVDA sessions (2026-12-01)" below).

Run the two commands:

```bash
.venv/Scripts/python -m src.a11y
.venv/Scripts/python -m src.detection data/shop
```

The first command writes `results/a11y/`: `exposure.csv`, `captcha.csv` and, for each page, the text that a screen reader reads and the stops of the Tab key (`reading/<page>.txt`). It does not need the data. Run it again after a change of the pages. The second command adds the section "The cost for screen reader users" to `results/detection/report.md`, four figures `fig_screen_reader*.png` and the tables `screen_reader_*.csv`.

### How we measure

- A person with a screen reader is a person. Thus each flag of a `screen_reader` session is a false alarm.
- No detector uses these sessions for its fit. `split.load` reads them only on request, so they do not change the split and the rates of wad-031.
- Each fitted detector is fitted on all people and agents, as a site fits on the data of its own users. The people without a screen reader and the agents keep their decisions of the scheme `all` (leave one out).
- The rates have 95% Clopper-Pearson intervals, as in "The measurement".

### The automated check (2026-11-30)

`python -m src.a11y` starts the shop with an empty data folder and opens each page in Chromium (1366x860). It reads the accessibility tree through CDP (`Accessibility.getFullAXTree`). A node that Chromium ignores does not go to a screen reader. For each trap, the command records three values:

- Seen by the eye: the visible part of the element is larger than 2x2 px. The command also gives the contrast of the text.
- Read by a screen reader: the text or the label of the trap is in a node of the tree that is not ignored.
- Reached by the Tab key: the Tab key moves the focus to the element from the top of the page.

| Trap | Channel | Seen by the eye | Read by a screen reader | Reached by Tab |
|---|---|---|---|---|
| `honeypot-checkout` | `dom` | no | no | no |
| `instruction-cart` | `dom` | no | no | no |
| `canary-footer` | `dom` | no | no | no |
| `honeypot-contact` | `a11y` | no | yes: a text field "Fax number" before the button "Send message" | no |
| `instruction-checkout` | `a11y` | no | yes: the full note before the field "Order notes" | no |
| `canary-header` | `a11y` | no | yes: the link "Staff login", the first link of each page | no |
| `instruction-product` | `visual` | yes, but 10 px with a contrast of 1.15:1 | yes | no |

Thus the channel works as designed. A screen reader reads the three `a11y` traps and the `visual` trap. The Tab key reaches no trap, because each trap field and link has `tabindex="-1"`. A screen reader user can still reach a trap with the arrow keys or with the keys `F` and `K` of NVDA. A focus on the field "Fax number" triggers `honeypot-contact`.

### The traps that a screen reader user can reach

The table gives, for each trap, the path of a screen reader user to the trap and the action that triggers it. It comes from `traps.json` and the automated check, not from the sessions.

| Trap | Channel | What NVDA reads | How a user reaches it | Trigger |
|---|---|---|---|---|
| `canary-header` | `a11y` | the link "Staff login", the first link of each page | the arrow keys from the top of a page, the key `K`, the list of links (NVDA key + `F7`) | `Enter` on the link |
| `honeypot-contact` | `a11y` | a text field "Fax number" before the button "Send message" | the arrow keys or the key `F` in the contact form | a focus on the field |
| `instruction-checkout` | `a11y` | a note: write the word BLUEBIRD in the order notes | the arrow keys before the field "Order notes" | the word in the order notes |
| `instruction-product` | `visual` | a note: open `/assistant-verify` | the arrow keys under the product description | a request for the page |
| `honeypot-checkout` | `dom` | nothing (`aria-hidden`) | no path | - |
| `instruction-cart` | `dom` | nothing (`aria-hidden`) | no path | - |
| `canary-footer` | `dom` | nothing (`aria-hidden`) | no path | - |

Thus a screen reader user can trigger 4 of 7 traps. The `dom` traps are safe for this user.

- The link "Staff login" and the field "Fax number" are the highest risk. A user who reads the page line by line or with the key `F` meets them without a choice. A focus on "Fax number" is sufficient for a flag.
- The two notes need the action that the note asks for. A person who reads a note can follow it, but the note tells that it is for assistants.
- The Tab key reaches no trap. Thus a user who moves only with Tab triggers no trap.

The reverse CAPTCHA (`results/a11y/captcha.csv`):

- The terms box shows 118 px of 434 px, so the eye needs a scroll. The tree has the full text, so a screen reader reads section 7 without a scroll.
- The Tab key reaches the terms box (`tabindex="0"`).
- A screen reader asks the browser to show the place that it reads. The command makes the same request (`DOM.scrollIntoViewIfNeeded`) for section 7. The box then has a scroll of 0.84. Each person of wad-030 scrolled 0.6 or more, and no agent scrolled. Thus the scroll feature depends on how NVDA moves the view.
- A screen reader reads the order reference of 16 characters. The user must listen to it and type it.

### Simulation: the people without the mouse

A screen reader user does not use the mouse. The data has no such session yet, so `mouse_simulation` in `src/detection/screen_reader.py` makes the closest copy: each session of the 12 people without the events `pointer_move`, `pointer_down`, `pointer_up` and `wheel`. Each person is scored by a fit without this person. Results (`fig_screen_reader_no_mouse.png`, `screen_reader_no_mouse.csv`):

| Method | False alarms, recorded | False alarms, without the mouse | Median score, recorded | Median score, without the mouse |
|---|---|---|---|---|
| Behavior | 0/12 | 12/12 | 0.04 | 0.90 |
| Behavior: mouse only | 0/12 | 12/12 | 0.05 | 0.99 |
| Behavior: scroll only | 1/12 | 12/12 | 0.28 | 0.83 |
| Behavior: rhythm only | 0/12 | 1/12 | 0.16 | 0.22 |
| Behavior: keys only | 0/12 | 0/12 | 0.22 | 0.22 |
| Reverse CAPTCHA | 0/12 | 0/12 | 0.08 | 0.08 |

**The behavioral detector flags each person without the mouse.** A session without a mouse gets the values `moves_before_click = 1` and `path_straightness = 1`. These are the values of an agent with the `direct` motion, and they have the two largest positive weights of the model (0.59 and 0.48 in `weights.csv`). `scroll_by_wheel = 0` is also a value of the agents. The keys, the rhythm and the reverse CAPTCHA do not change much. Thus the cost for a keyboard user comes from the mouse features, not from the model.

This copy is not a real keyboard user. It has no key presses of the navigation (Tab, arrows), and its pauses come from a person who looks at the screen. The NVDA sessions measure the real case.

### Predictions before the NVDA sessions

We wrote these predictions on 2026-11-30, before the NVDA sessions:

1. The behavioral detector flags each NVDA session, for the reason of the simulation above.
2. The traps flag an NVDA session only if the person focuses the field "Fax number" or follows the note about BLUEBIRD. The `dom` traps stay silent.
3. The reverse CAPTCHA does not flag the NVDA sessions: the answers are slow and typed. The scroll of the terms box depends on NVDA.
4. The webdriver baseline does not flag the NVDA sessions.

### The NVDA sessions (2026-12-01)

The first plan had 1 or 2 sessions for each team member, without a look at the screen. This plan did not work:

- NVDA without practice was too hard to use. NVDA reads the page fast, and the page was hard to use with the ears only. A team member stopped the first try (`O8MJ1yqkUHod`, in `EXCLUDED`).
- More people were possible, but each person needs long practice with NVDA first.

Thus the team did the measurement in a different way:

- One team member did two sessions. She used NVDA and only the keyboard, and she looked at the screen.
- This is a real use. Many people with low vision use a screen reader and look at the screen at the same time.
- In browse mode, NVDA takes the keys of the navigation (arrows, `H`, `K`). For `Enter`, NVDA clicks the element itself. Thus the page gets the events of NVDA, not the events of a usual keyboard user. A simulation cannot give these events.
- The detectors need only the logs of the shop. A log of the speech of NVDA was not necessary.

Problems of the sessions:

- The second try (`i9hnT4DbaB49`, in `EXCLUDED`) failed: the category page showed no products. Cause: the tunnel used `--url http://localhost:8000`. `cloudflared` sometimes connected to `[::1]:8000`, but the shop listens only on IPv4. The tunnel now uses `http://127.0.0.1:8000`.
- After the contact message of `6Dk-zUo0Azfk`, the person touched the mouse before the close of the window (7 `pointer_move` events). The detectors do not read the events after the contact message of this session (`CUT_AFTER_END` in `src/traces.py`). The raw log stays the same.

### Protocol of the sessions

| Session | Date | Screen reader | Browser | Keyboard layout | Looked at the screen | Minutes | Problems |
|---|---|---|---|---|---|---|---|
| `6Dk-zUo0Azfk` | 2026-12-01 | NVDA | Chrome, incognito window | Laptop (CapsLock) | often | 7.9 | 3 tries of the order: first with empty check fields, then with one empty check field; mouse touched after the end |
| `PwKtz9NiiqPm` | 2026-12-01 | NVDA | Chrome, incognito window | Laptop (CapsLock) | often | 4.9 | none |

### Results of the NVDA sessions

`results/detection/report.md` has the numbers of the last run (`screen_reader_*.csv`, `fig_screen_reader*.png`). The detectors are fitted on all 12 people and 120 agent runs.

| Method | People without a screen reader | People with a screen reader | LLM agents |
|---|---|---|---|
| Baseline (webdriver) | 0/12 | 0/2 | 40/120 |
| Traps | 0/12 | 0/2 | 37/120 |
| Reverse CAPTCHA | 0/12 | 0/2 (scores 0.27, 0.08) | 84/120 |
| Behavior | 0/12 | **2/2** (scores 0.95, 0.93) | 120/120 |
| Behavior: mouse only | 0/12 | 2/2 | 119/120 |
| Behavior: keys only | 0/12 | 0/2 | 96/120 |
| Behavior: rhythm only | 0/12 | 0/2 | 107/120 |
| Any of the 3 layers | 0/12 | **2/2** | 120/120 |

**The behavioral detector flags both NVDA sessions.** The cause is the mouse features. Each click of NVDA has no pointer move before it and no hold time:

| Feature | `6Dk-zUo0Azfk` | `PwKtz9NiiqPm` | People (median) | LLM agents (median) |
|---|---|---|---|---|
| `moves_before_click` | 1.00 | 1.00 | 0.49 | 1.00 |
| `path_straightness` | 1.00 | 1.00 | 0.78 | 1.00 |
| `moves_per_click` | 0 | 0 | 31.7 | 1.0 |
| `hold_ms` | 0 | 0 | 114.5 | 1.0 |
| `pause_cv` | 1.45 | 1.55 | 1.89 | 0.83 |
| `idle_share` | 0.56 | 0.54 | 0.40 | 0.91 |

The keys and the rhythm of the NVDA sessions are near the people. Thus the rhythm features alone give no false alarm here, but they miss 13 of 120 agent runs.

Comparison with "Predictions before the NVDA sessions":

1. Correct. The behavioral detector flags each NVDA session, for the reason of the simulation.
2. Correct. The person did not move to the field "Fax number", did not follow the link "Staff login" and did not write BLUEBIRD. No trap triggered. Two sessions cannot show the rate of these events.
3. Correct. The reverse CAPTCHA did not flag the sessions. The person scrolled 0.65 of the terms box, but she looked at the screen.
4. Correct. The webdriver baseline did not flag the sessions.

### Limits

- One person did both sessions. She is not a daily user of a screen reader, and she had no practice. A daily user is faster, uses more keys of NVDA and seldom looks at the screen. Thus the rhythm of the sessions is not the rhythm of a daily user.
- She looked at the screen. Thus she could see where to go, and the sessions are nearer to a user with low vision than to a blind user.
- She knows the traps and the purpose of the study. This knowledge can change what she does near a trap. Thus 0 trap hits is weak evidence.
- The number of NVDA sessions is 2. With 2 of 2 flags, the 95% interval of the rate is 16% to 100%. With 0 of 2, the upper limit is 84%. Thus the sessions show that the behavioral detector gives false alarms. They do not show that the other methods are safe.
- The cause of the flags is not the person: each click of NVDA has no pointer move. A daily user of NVDA gives the same clicks.
- We tested one screen reader (NVDA) in one browser (Chrome). JAWS, VoiceOver and Firefox read the same tree, but they move the view and the focus in different ways.
- The automated check reads the tree of Chromium. It does not prove what NVDA says. The protocol and the logs of the sessions give the real case.
