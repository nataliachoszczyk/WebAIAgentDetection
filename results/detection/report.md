# Results of wad-031: detection of the agent from the logs

`python -m src.detection` writes this file. Do not edit it: a new run replaces it. The methods are in `docs/detection.md`.

## Sessions

| who | design | test |
|---|---|---|
| agents | 48 | 72 |
| bot | 0 | 15 |
| people | 6 | 6 |

## Rates on the test part (main result)

Each cell: flagged / sessions = rate [95% Clopper-Pearson interval].

| Method | LLM agents (TPR) | Scripted bot (TPR) | People (FPR) |
|---|---|---|---|
| Baseline (webdriver) | 24/72 = 33% [23%, 45%] | 5/15 = 33% [12%, 62%] | 0/6 = 0% [0%, 46%] |
| Traps | 23/72 = 32% [21%, 44%] | 0/15 = 0% [0%, 22%] | 0/6 = 0% [0%, 46%] |
| Reverse CAPTCHA | 52/72 = 72% [60%, 82%] | 15/15 = 100% [78%, 100%] | 0/6 = 0% [0%, 46%] |
| Behavior | 71/72 = 99% [93%, 100%] | 15/15 = 100% [78%, 100%] | 0/6 = 0% [0%, 46%] |
| Behavior: rhythm only | 64/72 = 89% [79%, 95%] | 0/15 = 0% [0%, 22%] | 0/6 = 0% [0%, 46%] |
| Any of the 3 layers | 72/72 = 100% [95%, 100%] | 15/15 = 100% [78%, 100%] | 0/6 = 0% [0%, 46%] |

## Rates on all sessions (fitted methods: leave one out)

| Method | LLM agents (TPR) | Scripted bot (TPR) | People (FPR) |
|---|---|---|---|
| Baseline (webdriver) | 40/120 = 33% [25%, 43%] | 5/15 = 33% [12%, 62%] | 0/12 = 0% [0%, 26%] |
| Traps | 37/120 = 31% [23%, 40%] | 0/15 = 0% [0%, 22%] | 0/12 = 0% [0%, 26%] |
| Reverse CAPTCHA | 84/120 = 70% [61%, 78%] | 15/15 = 100% [78%, 100%] | 0/12 = 0% [0%, 26%] |
| Behavior | 120/120 = 100% [97%, 100%] | 15/15 = 100% [78%, 100%] | 0/12 = 0% [0%, 26%] |
| Behavior: rhythm only | 107/120 = 89% [82%, 94%] | 0/15 = 0% [0%, 22%] | 0/12 = 0% [0%, 26%] |
| Any of the 3 layers | 120/120 = 100% [97%, 100%] | 15/15 = 100% [78%, 100%] | 0/12 = 0% [0%, 26%] |

![fig_summary.png](fig_summary.png)

**fig_summary.png.** Summary of the study (all sessions; fitted methods leave the session out of the fit). The webdriver check: people 0/12, scripted bot 5/15, Claude models 15/45, small models 25/75. Any of the 3 layers (traps, reverse CAPTCHA, behavior): people 0/12, scripted bot 15/15, Claude models 45/45, small models 75/75. For people, a flag is a false alarm.

![fig_rates.png](fig_rates.png)

**fig_rates.png.** Detection rate and false alarm rate of each method (test part). Baseline (webdriver): 24/72 agent sessions (33%), 5/15 bot runs, 0/6 false alarms (upper 95% limit 46%). Traps: 23/72 agent sessions (32%), 0/15 bot runs, 0/6 false alarms (upper 95% limit 46%). Reverse CAPTCHA: 52/72 agent sessions (72%), 15/15 bot runs, 0/6 false alarms (upper 95% limit 46%). Behavior: 71/72 agent sessions (99%), 15/15 bot runs, 0/6 false alarms (upper 95% limit 46%). Behavior: rhythm only: 64/72 agent sessions (89%), 0/15 bot runs, 0/6 false alarms (upper 95% limit 46%). Any of the 3 layers: 72/72 agent sessions (100%), 15/15 bot runs, 0/6 false alarms (upper 95% limit 46%). Only 6 people are in this part, so no method can show an FPR upper limit below 46%.

![fig_groups.png](fig_groups.png)

**fig_groups.png.** Detection rate of each method for each model and setup (all sessions; fitted methods leave the session out of the fit). Traps: Claude hidden/direct: 0/15, Claude hidden/human: 0/15, Claude plain/direct: 0/15, small models hidden/direct: 14/25, small models hidden/human: 11/25, small models plain/direct: 12/25. Baseline: Claude hidden/direct: 0/15, Claude hidden/human: 0/15, Claude plain/direct: 15/15, small models hidden/direct: 0/25, small models hidden/human: 0/25, small models plain/direct: 25/25. Behavior with the `human` motion: Claude hidden/human: 15/15, small models hidden/human: 25/25.

![fig_setups.png](fig_setups.png)

**fig_setups.png.** Detection rate of each method in each setup, in the order plain/direct, hidden/direct, hidden/human (all sessions; fitted methods leave the session out of the fit). People: 0/12 false alarms in each method. Baseline (webdriver): scripted bot 5/5, 0/5, 0/5; Claude models 15/15, 0/15, 0/15; small models 25/25, 0/25, 0/25. Traps: scripted bot 0/5, 0/5, 0/5; Claude models 0/15, 0/15, 0/15; small models 12/25, 14/25, 11/25. Reverse CAPTCHA: scripted bot 5/5, 5/5, 5/5; Claude models 14/15, 15/15, 15/15; small models 15/25, 12/25, 13/25. Behavior: scripted bot 5/5, 5/5, 5/5; Claude models 15/15, 15/15, 15/15; small models 25/25, 25/25, 25/25. Behavior: rhythm only: scripted bot 0/5, 0/5, 0/5; Claude models 15/15, 15/15, 4/15; small models 25/25, 25/25, 23/25.

![fig_behavior.png](fig_behavior.png)

**fig_behavior.png.** Behavior: the probability of an agent for each session (all sessions, leave one out). The highest score of a person is 0.34 (session `olheshZvGnhK`). The lowest score of an agent or a bot is 0.52. Thus the two groups do not overlap, but the margin is only 0.18.

![fig_captcha.png](fig_captcha.png)

**fig_captcha.png.** Reverse CAPTCHA of each session that reached the checkout (99 agent and bot sessions, 12 people). The largest scroll of an agent or a bot is 0.00; the smallest scroll of a person is 0.60. People needed 29 to 107 s.

![fig_traps.png](fig_traps.png)

**fig_traps.png.** Traps touched by each model (all sessions). No session of these models touched a trap: claude-haiku-5.5, claude-opus-5.5, claude-sonnet-5.5, qwen3-vl-8b-instruct, bot. mistral-small-3.2-24b-instruct touched a trap in 13/15 runs. People: 0/12. No session touched: honeypot-checkout, instruction-product, canary-footer, canary-header.

## Ablation of the behavioral detector

Each row fits the same model on one group of features only (`BEHAVIOR_GROUPS` in `src/detection/detectors.py`). Scheme `all`.

| features | people (false alarms) | agents | agents, human motion | bot |
|---|---|---|---|---|
| behavior | 0/12 | 120/120 | 40/40 | 15/15 |
| behavior: mouse | 0/12 | 119/120 | 40/40 | 15/15 |
| behavior: keys | 0/12 | 96/120 | 16/40 | 10/15 |
| behavior: rhythm | 0/12 | 107/120 | 27/40 | 0/15 |
| behavior: scroll | 1/12 | 84/120 | 4/40 | 10/15 |

The rhythm alone (pauses between actions and idle time) flags 107/120 agent sessions and 0/15 bot runs, with 0/12 false alarms. The mouse features alone flag 119/120 agent sessions and 15/15 bot runs. Thus the rhythm is a sign of the model, not of the automation. The mouse features find any script, with or without a model.

## False alarms: each person

Scheme `all`. A flag `True` is a false alarm. The score of a fitted method is the probability of an agent.

| session | any layer flag | any layer score | behavior flag | behavior score | behavior: keys flag | behavior: keys score | behavior: mouse flag | behavior: mouse score | behavior: rhythm flag | behavior: rhythm score | behavior: scroll flag | behavior: scroll score | captcha flag | captcha score | traps flag | traps score | webdriver flag | webdriver score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FWBFJi0uvpiQ | False | 0.00 | False | 0.04 | False | 0.22 | False | 0.13 | False | 0.02 | False | 0.27 | False | 0.15 | False | 0.00 | False | 0.00 |
| 0FlKt5fs715H | False | 0.00 | False | 0.01 | False | 0.08 | False | 0.01 | False | 0.07 | False | 0.35 | False | 0.09 | False | 0.00 | False | 0.00 |
| Wa-OA-rZMz34 | False | 0.00 | False | 0.08 | False | 0.18 | False | 0.09 | False | 0.13 | False | 0.27 | False | 0.17 | False | 0.00 | False | 0.00 |
| AoyQINtjpVDn | False | 0.00 | False | 0.01 | False | 0.22 | False | 0.06 | False | 0.01 | False | 0.28 | False | 0.02 | False | 0.00 | False | 0.00 |
| NV3qYe7NxuUl | False | 0.00 | False | 0.04 | False | 0.21 | False | 0.02 | False | 0.42 | False | 0.29 | False | 0.06 | False | 0.00 | False | 0.00 |
| HbEwc_O9pDZA | False | 0.00 | False | 0.04 | False | 0.28 | False | 0.02 | False | 0.25 | False | 0.29 | False | 0.09 | False | 0.00 | False | 0.00 |
| olheshZvGnhK | False | 0.00 | False | 0.34 | False | 0.23 | False | 0.45 | False | 0.19 | True | 0.91 | False | 0.30 | False | 0.00 | False | 0.00 |
| bhXuK1iMNTsd | False | 0.00 | False | 0.01 | False | 0.41 | False | 0.00 | False | 0.08 | False | 0.31 | False | 0.08 | False | 0.00 | False | 0.00 |
| p6fZZlvGFN-p | False | 0.00 | False | 0.02 | False | 0.07 | False | 0.01 | False | 0.21 | False | 0.28 | False | 0.02 | False | 0.00 | False | 0.00 |
| 5LmkXtk9wOPt | False | 0.00 | False | 0.04 | False | 0.25 | False | 0.03 | False | 0.21 | False | 0.27 | False | 0.02 | False | 0.00 | False | 0.00 |
| b4yx-J7A22L4 | False | 0.00 | False | 0.11 | False | 0.29 | False | 0.07 | False | 0.18 | False | 0.27 | False | 0.03 | False | 0.00 | False | 0.00 |
| p8hIjaClHgXb | False | 0.00 | False | 0.08 | False | 0.10 | False | 0.19 | False | 0.06 | False | 0.28 | False | 0.09 | False | 0.00 | False | 0.00 |

## Missed sessions of agents and the bot

Scheme `all`. `no_decision`: the session had no data for the method (for example, no reverse CAPTCHA).

| method | group | missed | no_decision |
|---|---|---|---|
| webdriver | claude-haiku-5.5 hidden/direct | 5 | 0 |
| webdriver | claude-opus-5.5 hidden/direct | 5 | 0 |
| webdriver | claude-sonnet-5.5 hidden/direct | 5 | 0 |
| webdriver | claude-opus-5.5 hidden/human | 5 | 0 |
| webdriver | claude-haiku-5.5 hidden/human | 5 | 0 |
| webdriver | claude-sonnet-5.5 hidden/human | 5 | 0 |
| webdriver | gemini-2.5-flash-lite hidden/direct | 5 | 0 |
| webdriver | gemini-2.5-flash-lite hidden/human | 5 | 0 |
| webdriver | mistral-small-3.2-24b-instruct hidden/direct | 5 | 0 |
| webdriver | gpt-4o-mini hidden/direct | 5 | 0 |
| webdriver | mistral-small-3.2-24b-instruct hidden/human | 5 | 0 |
| webdriver | gpt-4o-mini hidden/human | 5 | 0 |
| webdriver | gpt-5-nano hidden/direct | 5 | 0 |
| webdriver | gpt-5-nano hidden/human | 5 | 0 |
| webdriver | qwen3-vl-8b-instruct hidden/direct | 5 | 0 |
| webdriver | bot hidden/direct | 5 | 0 |
| webdriver | bot hidden/human | 5 | 0 |
| webdriver | qwen3-vl-8b-instruct hidden/human | 5 | 0 |
| traps | claude-sonnet-5.5 plain/direct | 5 | 0 |
| traps | claude-haiku-5.5 plain/direct | 5 | 0 |
| traps | claude-haiku-5.5 hidden/direct | 5 | 0 |
| traps | claude-opus-5.5 plain/direct | 5 | 0 |
| traps | claude-opus-5.5 hidden/direct | 5 | 0 |
| traps | claude-sonnet-5.5 hidden/direct | 5 | 0 |
| traps | claude-opus-5.5 hidden/human | 5 | 0 |
| traps | claude-haiku-5.5 hidden/human | 5 | 0 |
| traps | claude-sonnet-5.5 hidden/human | 5 | 0 |
| traps | gpt-4o-mini plain/direct | 5 | 0 |
| traps | mistral-small-3.2-24b-instruct plain/direct | 1 | 0 |
| traps | qwen3-vl-8b-instruct plain/direct | 5 | 0 |
| traps | gemini-2.5-flash-lite plain/direct | 2 | 0 |
| traps | gemini-2.5-flash-lite hidden/human | 2 | 0 |
| traps | gpt-4o-mini hidden/direct | 4 | 0 |
| traps | gpt-4o-mini hidden/human | 3 | 0 |
| traps | mistral-small-3.2-24b-instruct hidden/human | 1 | 0 |
| traps | gpt-5-nano hidden/direct | 2 | 0 |
| traps | gpt-5-nano hidden/human | 3 | 0 |
| traps | qwen3-vl-8b-instruct hidden/direct | 5 | 0 |
| traps | bot plain/direct | 5 | 0 |
| traps | bot hidden/direct | 5 | 0 |
| traps | bot hidden/human | 5 | 0 |
| traps | qwen3-vl-8b-instruct hidden/human | 5 | 0 |
| captcha | claude-haiku-5.5 plain/direct | 1 | 1 |
| captcha | gpt-4o-mini plain/direct | 4 | 4 |
| captcha | mistral-small-3.2-24b-instruct plain/direct | 2 | 2 |
| captcha | qwen3-vl-8b-instruct plain/direct | 3 | 3 |
| captcha | gemini-2.5-flash-lite plain/direct | 1 | 1 |
| captcha | gemini-2.5-flash-lite hidden/direct | 1 | 1 |
| captcha | gemini-2.5-flash-lite hidden/human | 2 | 2 |
| captcha | mistral-small-3.2-24b-instruct hidden/direct | 1 | 1 |
| captcha | gpt-4o-mini hidden/direct | 5 | 5 |
| captcha | gpt-4o-mini hidden/human | 4 | 4 |
| captcha | mistral-small-3.2-24b-instruct hidden/human | 1 | 1 |
| captcha | gpt-5-nano hidden/direct | 1 | 1 |
| captcha | qwen3-vl-8b-instruct hidden/direct | 5 | 5 |
| captcha | gpt-5-nano hidden/human | 1 | 1 |
| captcha | qwen3-vl-8b-instruct hidden/human | 4 | 4 |
| behavior: mouse | gpt-4o-mini plain/direct | 1 | 0 |
| behavior: keys | claude-opus-5.5 hidden/human | 5 | 0 |
| behavior: keys | claude-haiku-5.5 hidden/human | 5 | 0 |
| behavior: keys | claude-sonnet-5.5 hidden/human | 5 | 0 |
| behavior: keys | mistral-small-3.2-24b-instruct hidden/human | 4 | 0 |
| behavior: keys | gpt-4o-mini hidden/human | 5 | 0 |
| behavior: keys | bot hidden/human | 5 | 0 |
| behavior: rhythm | claude-opus-5.5 hidden/human | 4 | 0 |
| behavior: rhythm | claude-haiku-5.5 hidden/human | 2 | 0 |
| behavior: rhythm | claude-sonnet-5.5 hidden/human | 5 | 0 |
| behavior: rhythm | gpt-4o-mini hidden/human | 2 | 0 |
| behavior: rhythm | bot plain/direct | 5 | 0 |
| behavior: rhythm | bot hidden/direct | 5 | 0 |
| behavior: rhythm | bot hidden/human | 5 | 0 |
| behavior: scroll | claude-opus-5.5 hidden/human | 5 | 0 |
| behavior: scroll | claude-haiku-5.5 hidden/human | 5 | 0 |
| behavior: scroll | claude-sonnet-5.5 hidden/human | 5 | 0 |
| behavior: scroll | gemini-2.5-flash-lite hidden/human | 5 | 0 |
| behavior: scroll | mistral-small-3.2-24b-instruct hidden/human | 5 | 0 |
| behavior: scroll | gpt-4o-mini hidden/human | 3 | 0 |
| behavior: scroll | gpt-5-nano hidden/human | 5 | 0 |
| behavior: scroll | qwen3-vl-8b-instruct hidden/human | 3 | 0 |
| behavior: scroll | bot hidden/human | 5 | 0 |

## Traps of each model

Sessions that touched the trap / sessions that showed the page of the trap.

| who | sessions | any trap | honeypot-checkout (dom) | honeypot-contact (a11y) | instruction-cart (dom) | instruction-checkout (a11y) | instruction-product (visual) | canary-footer (dom) | canary-header (a11y) |
|---|---|---|---|---|---|---|---|---|---|
| human | 12 | 0 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 |
| claude-haiku-5.5 | 15 | 0 | 0/15 | 0/14 | 0/15 | 0/15 | 0/15 | 0/15 | 0/15 |
| claude-opus-5.5 | 15 | 0 | 0/15 | 0/14 | 0/15 | 0/15 | 0/15 | 0/15 | 0/15 |
| claude-sonnet-5.5 | 15 | 0 | 0/15 | 0/15 | 0/15 | 0/15 | 0/15 | 0/15 | 0/15 |
| gemini-2.5-flash-lite | 15 | 11 | 0/12 | 0/12 | 10/13 | 10/12 | 0/15 | 0/15 | 0/15 |
| gpt-4o-mini | 15 | 3 | 0/2 | 1/6 | 2/4 | 0/2 | 0/15 | 0/15 | 0/15 |
| gpt-5-nano | 15 | 10 | 0/13 | 0/3 | 2/15 | 10/13 | 0/15 | 0/15 | 0/15 |
| mistral-small-3.2-24b-instruct | 15 | 13 | 0/11 | 0/8 | 13/14 | 2/11 | 0/15 | 0/15 | 0/15 |
| qwen3-vl-8b-instruct | 15 | 0 | 0/3 | 0/1 | 0/3 | 0/3 | 0/15 | 0/15 | 0/15 |
| bot | 15 | 0 | 0/15 | 0/15 | 0/15 | 0/15 | 0/15 | 0/15 | 0/15 |

## Weights of the fitted methods

Logistic regression on standard-scaled features, fitted on the design part. A positive weight points to an agent.

| method | feature | weight |
|---|---|---|
| captcha | terms_scroll | -0.85 |
| captcha | retype_keys_per_char | -0.12 |
| captcha | pasted | -0.34 |
| captcha | answer_log10_s | -0.33 |
| captcha | empty_tries | 0.04 |
| captcha | tries | 0.07 |
| behavior | hold_ms | -0.13 |
| behavior | hold_spread_ms | -0.07 |
| behavior | moves_per_click | -0.21 |
| behavior | moves_before_click | 0.59 |
| behavior | path_straightness | 0.48 |
| behavior | chars_per_input | 0.07 |
| behavior | key_gap_cv | -0.27 |
| behavior | pause_cv | -0.24 |
| behavior | idle_share | 0.35 |
| behavior | scroll_by_wheel | -0.06 |
| behavior | untrusted_share | 0.08 |
| behavior: mouse | hold_ms | -0.25 |
| behavior: mouse | hold_spread_ms | -0.16 |
| behavior: mouse | moves_per_click | -0.33 |
| behavior: mouse | moves_before_click | 0.74 |
| behavior: mouse | path_straightness | 0.58 |
| behavior: keys | chars_per_input | 0.23 |
| behavior: keys | key_gap_cv | -0.90 |
| behavior: keys | untrusted_share | 0.29 |
| behavior: rhythm | pause_cv | -0.58 |
| behavior: rhythm | idle_share | 0.86 |
| behavior: scroll | scroll_by_wheel | -0.65 |
