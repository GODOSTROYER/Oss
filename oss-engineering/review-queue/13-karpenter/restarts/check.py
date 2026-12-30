"""Check the saved controller schedules against the elapsed-time rule and timing model."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from timing import END, MS, S, due, require


def seconds(value):
    whole, frac = divmod(value, S)
    return f"{whole}.{frac:09d}".rstrip("0").rstrip(".") + "s"


def interval(side, age):
    return 5 * S if side == "base" else min(30 * S, max(5 * S, age // 4))


def schedule(side, phase):
    elapsed = 0
    polls = 1
    while elapsed < END:
        elapsed += interval(side, elapsed + phase * MS)
        polls += 1
    if side == "after":
        predicted = due(phase)
        if predicted < END:
            predicted += 30 * S
        require(predicted == elapsed, "timer simulation differs from timing.py")
    return polls, elapsed - END


def expected():
    # Transient errors and the status conflict have no positive timer.
    successful = (0, 3, 19, 20, 70, 119, 120, 220)
    for side in ("base", "after"):
        for path in ("ready", "unregistered"):
            # A ready Node also needs a final NodeClaim lifecycle pass.
            extra = int(path == "ready")
            for label, phase in (("0s", 0), ("750ms", 750 * MS), ("999.999999ms", S - 1)):
                waits = " ".join(seconds(interval(side, t * S + phase)) for t in successful)
                yield f"RESTART {side} {path} offset={label} calls={12 + extra} delays=[{waits}]"
            for phase in (159, 160):
                polls, lag = schedule(side, phase)
                yield f"TIMER {side} {path} offset={phase}ms calls={polls + extra} lag_ns={lag}"


if __name__ == "__main__":
    require((HERE / "results.log").read_text().splitlines() == list(expected()), "restart results")
    cases = (HERE / "interval.log").read_text().splitlines()
    passed = [line for line in cases if "--- PASS: TestInstanceTerminationPollInterval/" in line]
    require(len(passed) == 13 and "PASS" in cases, "missing interval checks")
    print("Matched 20 restart schedules and verified 13 interval test results.")
