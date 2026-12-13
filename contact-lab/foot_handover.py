"""Sagittal quadruped support-handover pilot. Standard library; run as a script."""

import csv
from itertools import product
from math import degrees
from pathlib import Path
from statistics import mean

POLICIES = ("clock", "wait34", "wait40", "wait80", "raw", "confirm3", "oracle")
DELAYS = (0, 20, 50, 80)
LAGS = (0, 10)
WIDTHS = (0, 2, 8)
ONSETS = (2, 6, 10)


def event_start(policy, delay, lag, width, onset):
    fixed = {"clock": 0, "wait34": 34, "wait40": 40, "wait80": 80, "oracle": delay}
    if policy in fixed:
        return fixed[policy]
    needed = {"raw": 1, "confirm3": 3}[policy]
    streak = 0
    for t in range(0, 101, 2):  # scheduled landing is t=0 ms
        switch = (t >= delay + lag) or (onset <= t < onset + width and t < delay)
        streak = streak + 1 if switch else 0
        if streak >= needed:
            return t
    return 100  # prescribed timeout, not an emergency response


def simulate(policy, delay, lag, width, onset, dt_ms=1, *, trace=None):
    m, inertia, arm, gravity = 12.0, 0.40, 0.24, 9.81
    z = vz = theta = omega = drop = pitch = 0.0
    start = event_start(policy, delay, lag, width, onset)
    dt = dt_ms / 1000.0
    for step in range(round(500 / dt_ms)):
        t = step * dt_ms
        w = max(0.0, min(1.0, (t - start) / 20.0))  # common 20 ms load ramp
        force = m * (gravity - 144.0 * z - 24.0 * vz)
        torque = inertia * (-196.0 * theta - 28.0 * omega)
        front, rear = (force + torque / arm) / 2.0, (force - torque / arm) / 2.0

        def foot(f):
            return max(0.0, min(90.0, f))

        # Old front stays available until unloaded. No new-foot force in flight.
        ff = foot(front * (1.0 - w)) + (foot(front * w) if t >= delay else 0.0)
        fr = 2.0 * foot(rear / 2.0)
        vz += ((ff + fr) / m - gravity) * dt
        omega += arm * (ff - fr) / inertia * dt
        z += vz * dt
        theta += omega * dt
        if trace is not None:
            trace.append((t + dt_ms, -1000 * z, degrees(theta)))
        drop, pitch = max(drop, -z), max(pitch, abs(theta))
    return dict(
        policy=policy,
        touchdown_ms=delay,
        lag_ms=lag,
        pulse_ms=width,
        onset_ms=onset,
        switch_start_ms=start,
        peak_drop_mm=drop * 1000.0,
        peak_pitch_deg=degrees(pitch),
    )


def checks():
    for d in DELAYS:
        assert event_start("raw", d, 0, 0, 2) == d
        assert event_start("confirm3", d, 0, 0, 2) == d + 4
        assert simulate("oracle", d, 0, 0, 2)["peak_drop_mm"] < 1e-9
    assert event_start("confirm3", 50, 10, 2, 6) == 64
    assert event_start("confirm3", 50, 10, 8, 6) == 10
    assert simulate("clock", 50, 0, 0, 6)["peak_drop_mm"] > 0.0


def main():
    checks()
    rows = [simulate(*c) for c in product(POLICIES, DELAYS, LAGS, WIDTHS, ONSETS)]
    out = Path(__file__).with_name("foot_handover.csv")
    with out.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} rows; grid mean (not a field risk estimate)")
    for policy in POLICIES:
        r = [x for x in rows if x["policy"] == policy]
        print(
            policy,
            *(
                f"{mean(x[k] for x in r):.2f}"
                for k in ("peak_drop_mm", "peak_pitch_deg", "switch_start_ms")
            ),
        )
    print("Example: touchdown=50, lag=10, onset=6; rows: pulse, policy, drop, start")
    for x in rows:
        if (x["touchdown_ms"], x["lag_ms"], x["onset_ms"]) == (50, 10, 6):
            print(
                x["pulse_ms"],
                x["policy"],
                round(x["peak_drop_mm"], 3),
                x["switch_start_ms"],
            )
    err = max(
        abs(
            x["peak_drop_mm"]
            - simulate(
                x["policy"],
                x["touchdown_ms"],
                x["lag_ms"],
                x["pulse_ms"],
                x["onset_ms"],
                dt_ms=0.5,
            )["peak_drop_mm"]
        )
        for x in rows
    )
    print(f"Max peak-drop difference, 1 ms vs 0.5 ms integration: {err:.4f} mm")


if __name__ == "__main__":
    main()
