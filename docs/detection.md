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
