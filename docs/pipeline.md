# The detection pipeline

People and LLM agents do the same four tasks in the test shop. The shop records the mouse, the keys, the scroll, the pages and the forms. Four methods read this record and decide for each session: agent or person. Details and results: [`detection.md`](detection.md).

```mermaid
flowchart TD
    S["<b>Session in the test shop</b><br/>a person, an LLM agent or a script does the four tasks"]
    S --> LOG["<b>Record of the session</b><br/>mouse moves and clicks, keys, scroll, pages,<br/>trap events, answers of the security check"]

    LOG --> B["<b>Baseline (webdriver)</b><br/>the usual check of simple bot protection<br/>reads the browser fingerprint<br/>AGENT: navigator.webdriver = true<br/>or 'HeadlessChrome' in the user agent<br/>PERSON: none of the two<br/><i>not part of the decision of the system,<br/>only a reference to compare with</i>"]
    LOG --> T["<b>Traps</b><br/>7 hidden fields, notes and links<br/>AGENT: the session touches at least one trap<br/>PERSON: the session touches no trap"]
    LOG --> C["<b>Reverse CAPTCHA</b><br/>6 numbers of the security check:<br/>scroll of the terms, keys, paste, time, tries<br/>a logistic regression turns them into<br/>a probability of an agent from 0 to 1<br/>AGENT: probability 0.5 or more<br/>PERSON: probability less than 0.5,<br/>or the session did not reach the check"]
    LOG --> H["<b>Behavior</b><br/>11 numbers of the full session:<br/>mouse, keys, pauses, scroll<br/>a logistic regression turns them into<br/>a probability of an agent from 0 to 1<br/>AGENT: probability 0.5 or more<br/>PERSON: probability less than 0.5"]

    T --> ANY["<b>Decision of the system</b><br/>AGENT: the traps, the reverse CAPTCHA<br/>or the behavior says agent<br/>PERSON: all three say person"]
    C --> ANY
    H --> ANY

    B -- "decision of the baseline" --> EVAL["<b>Evaluation (no new decision)</b><br/>the two decisions are checked separately on the same sessions<br/>the label of each session gives the truth: person or agent<br/>detection rate = agent sessions flagged as agent / all agent sessions<br/>false alarm rate = people flagged as agent / all people<br/>result: how much the system adds to the usual check"]
    ANY -- "decision of the system" --> EVAL
```

We also measure each method alone, with the same two rates.

## The logistic regression

The reverse CAPTCHA and the behavior use the same small model:

1. Take the numbers of the session. Use a log scale for the numbers with long tails (hold time, moves per click, characters per input).
2. Put each number on a standard scale: (value − mean) / standard deviation of the training sessions.
3. Add the numbers with one weight for each number: `s = b + w1·x1 + … + wn·xn`.
4. Turn the sum into a probability: `p = 1 / (1 + e^(−s))`. Agent if `p ≥ 0.5`.

The model learns the weights from sessions with a known label (person = 0, agent = 1). A positive weight pushes to "agent", a negative weight pushes to "person". A strong L2 penalty keeps the weights small, because the data has only 12 people. Balanced class weights give the 12 people the same total weight as the 120 agent runs.

Example: in the behavior, `moves_before_click` and `path_straightness` have the largest positive weights. A click without a mouse path gets the value 1 of an agent, and the sum moves to "agent".

## The measurement

- Each session starts from a link with a label: person, LLM agent, scripted bot or screen reader user.
- The fitted methods learn on one part of the sessions and are measured on the other part. They do not see the setup of the laptop.
- **Controls:** the scripted bot (a script without a model) and the screen reader sessions (people without a mouse).
- **Transfer:** a method learns without one model and is measured on this model.
- Each rate has a 95% Clopper-Pearson interval.
