"""Constructive load-range counterexample; a floating four-slider MuJoCo bench."""

import csv
from pathlib import Path

import mujoco as mj
import numpy as np

FEET = {
    "FL": (0.21, 0.14),
    "FR": (0.21, -0.14),
    "RL": (-0.21, 0.14),
    "RR": (-0.21, -0.14),
}


def model(dt):
    blocks, legs, actuators, sensors = [], [], [], []
    for name, (x, y) in FEET.items():
        pad = '<geom type="box" size=".09 .07 .02" mass=".3"/>'
        plate_joint = (
            (
                '<joint name="plate" type="slide" axis="0 0 1" '
                'stiffness="60000" damping="140"/>'
            )
            if name == "FR"
            else ""
        )
        blocks.append(
            f'<body pos="{x} {y} -.02" gravcomp="1">{plate_joint}{pad}</body>'
        )
        legs.append(
            f'<body pos="{x} {y} -.27"><joint name="{name}" type="slide" '
            f'axis="0 0 1" damping="5"/><geom type="sphere" size=".025" mass=".15"/>'
            f'<site name="{name}" type="sphere" size=".028"/></body>'
        )
        actuators.append(
            f'<position joint="{name}" kp="4500" kv="45" forcerange="-130 130"/>'
        )
        sensors.append(f'<touch name="{name}" site="{name}"/>')
    xml = f"""<mujoco><option timestep="{dt}" integrator="implicitfast"/>
      <worldbody>{"".join(blocks)}<body name="base" pos="0 0 .293"><freejoint/>
      <inertial pos="-.045 0 0" mass="11.4" diaginertia=".16 .30 .38"/>
      <geom type="box" size=".22 .14 .04" contype="0" conaffinity="0"/>
      <site name="imu"/>{"".join(legs)}</body></worldbody>
      <actuator>{"".join(actuators)}</actuator><sensor>{"".join(sensors)}
      <accelerometer site="imu"/><gyro site="imu"/></sensor></mujoco>"""
    return mj.MjModel.from_xml_string(xml)


def ramp(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def run(depth_mm, threshold, dt, *, trace=None):
    m = model(dt)
    d = mj.MjData(m)
    base, plate = m.body("base").id, m.joint("plate").id
    plate_q = m.jnt_qposadr[plate]
    fr0, fr_probe = 0.012, 0.012 - depth_mm / 1000
    d.ctrl[1] = fr0
    for _ in range(round(3.0 / dt)):
        mj.mj_step(m, d)
    assert np.max(np.abs(d.qvel)) < 0.004, "preconditioning did not settle"
    static_load = sum(d.sensordata[:4])
    assert abs(static_load - 12 * 9.81) < 1.0, static_load
    z0 = d.xpos[base, 2]
    pre, after = [], []
    failed_at = None
    for i in range(round(0.65 / dt)):
        t = i * dt
        probing = i < round(0.2 / dt)
        u = ramp((t - 0.2) / 0.1)
        d.ctrl[0] = 0.050 * u
        d.ctrl[1] = fr0 + (fr_probe - fr0) * ramp(t / 0.10) + (-0.010 - fr_probe) * u
        mj.mj_step(m, d)
        # The four touch channels report normal contact force. Failure belongs
        # to the environment and is never an input to the scripted controller.
        fr = float(d.sensordata[1])
        tilt = np.degrees(np.arccos(np.clip(d.xmat[base, 8], -1, 1)))
        if trace is not None:
            trace.append((1000 * t, fr, 1000 * (z0 - d.xpos[base, 2]), tilt))
        record = np.r_[d.sensordata.copy(), d.xpos[base, 2], tilt]
        (pre if probing else after).append(record)
        if failed_at is None and fr > threshold:
            failed_at = t
            m.jnt_stiffness[plate] = 3500
            m.qpos_spring[plate_q] = -0.025
    pre, after = np.stack(pre), np.stack(after)
    assert np.isfinite(after).all() and np.isfinite(pre).all()
    row = dict(
        depth_mm=depth_mm,
        threshold_N=threshold,
        dt_ms=1000 * dt,
        static_total_N=round(static_load, 4),
        pre_peak_FR_N=round(pre[:, 1].max(), 4),
        post_peak_FR_N=round(after[:, 1].max(), 4),
        post_peak_drop_mm=round(1000 * max(0.0, z0 - after[:, -2].min()), 4),
        post_peak_tilt_deg=round(after[:, -1].max(), 4),
        failure_ms=None if failed_at is None else round(failed_at * 1000, 3),
    )
    return row, pre


def main():
    rows = []
    for dt in (0.001, 0.0005):
        for depth in (0, 4, 10):
            ref, obs = run(depth, np.inf, dt)
            for threshold in (20, 30, 40, 50, np.inf):
                row, tested = (
                    run(depth, threshold, dt)
                    if np.isfinite(threshold)
                    else (ref.copy(), obs)
                )
                same = np.array_equal(tested, obs)
                if ref["pre_peak_FR_N"] < threshold:
                    assert same
                row["identical_pre_trace_vs_intact"] = same
                rows.append(row)
    assert any(
        r["identical_pre_trace_vs_intact"]
        and r["failure_ms"] is not None
        and r["failure_ms"] >= 200
        for r in rows
    )
    out = Path(__file__).with_name("support_evidence.csv")
    with out.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    print("MuJoCo", mj.__version__, "NumPy", np.__version__, len(rows), "rows")
    for r in rows:
        if r["dt_ms"] == 1 or r["depth_mm"] == 4:
            print(*r.values())


if __name__ == "__main__":
    main()
