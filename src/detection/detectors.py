"""The detectors of wad-031. Each detector reads only a `Session` of src/detection/split.py, never its label.

A detector gives a score for each session and a decision `flag` (True: an agent). `decided` is False when the
session has no data for the detector, for example no reverse CAPTCHA. Such a session is not flagged.
"""

from dataclasses import dataclass


@dataclass
class Result:
    score: float
    flag: bool
    decided: bool = True
    reason: str = ""


class Baseline:
    """wad-014: the check of `navigator.webdriver` and of `HeadlessChrome` in the user agent.

    Simple bot protection does this check. It is the reference point for the other methods.
    """

    name, layer, fitted = "webdriver", "fingerprint", False

    def fit(self, sessions, y):
        return self

    def __call__(self, session):
        found = [name for name, value in session.fingerprint.items() if value]
        return Result(float(bool(found)), bool(found), reason=";".join(found))
