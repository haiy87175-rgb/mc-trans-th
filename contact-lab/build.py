"""Build the offline explorer from fresh model runs, never from external files."""

from itertools import product
from pathlib import Path
import json
import math

import foot_handover as hand
import support_evidence as bench


def series(trace, stride):
    return [[round(float(x), 5) for x in row] for row in trace[::stride]]


def generate():
    hand.checks()
    grid, curves, plates = {}, {}, {}
    for delay, lag, width, onset in product(
        hand.DELAYS, hand.LAGS, hand.WIDTHS, hand.ONSETS
    ):
        key = f"{delay}-{lag}-{width}-{onset}"
        grid[key] = {}
        for policy in hand.POLICIES:
            trace = []
            row = hand.simulate(policy, delay, lag, width, onset, trace=trace)
            start = row["switch_start_ms"]
            # Dynamics depend on the event times, not the name of the policy.
            code = f"{delay}-{start}"
            curves[code] = dict(
                points=series(trace, 2),
                drop=row["peak_drop_mm"],
                pitch=row["peak_pitch_deg"],
                start=start,
            )
            grid[key][policy] = code
    for depth in (0, 4, 10):
        intact, ref = bench.run(depth, math.inf, 0.001)
        for threshold in (20, 30, 40, 50, math.inf):
            trace = []
            row, pre = bench.run(depth, threshold, 0.001, trace=trace)
            same = bool(bench.np.array_equal(pre, ref))
            if threshold > intact["pre_peak_FR_N"] and not same:
                raise RuntimeError("Unexpected divergence during probing")
            code = f"{depth}-{'ref' if math.isinf(threshold) else threshold}"
            plates[code] = dict(
                points=series(trace, 2),
                same=same,
                failure=row["failure_ms"],
                drop=row["post_peak_drop_mm"],
                pitch=row["post_peak_tilt_deg"],
                peak=row["pre_peak_FR_N"],
            )
    return dict(grid=grid, curves=curves, plates=plates)


def main():
    here = Path(__file__).resolve().parent
    data = generate()
    page = (here / "explorer.template.html").read_text(encoding="utf8")
    encoded = json.dumps(data, allow_nan=False, separators=(",", ":"))
    if page.count("CONTACT_LAB_RESULTS") != 1:
        raise ValueError("Expected one data slot")
    (here / "index.html").write_text(
        page.replace("CONTACT_LAB_RESULTS", encoded), encoding="utf8"
    )
    print(
        len(data["grid"]) * len(hand.POLICIES),
        "handover cases,",
        len(data["plates"]),
        "plate cases",
    )


if __name__ == "__main__":
    main()
