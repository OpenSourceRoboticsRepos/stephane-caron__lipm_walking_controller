#!/usr/bin/env python3
"""Headless analysis of the bundled HRP-4 stair-climbing log (logs/2019-02-21_stair_climbing.flat).

Uses the repository's own mc_log_ui reader (read_flat) and the series of its "User plots"
(etc/mc_log_ui/custom_plot.json), reproduces the paper's Fig. 4 (DCM tracking) and Fig. 5
(ZMP tracking) as PNGs, prints tracking metrics and compares parameters with the paper.
Prints "[demo] RESULT: PASS|FAIL".
"""
import json
import os
import sys


import numpy as np

repo = sys.argv[1] if len(sys.argv) > 1 else "/repo"
out = sys.argv[2] if len(sys.argv) > 2 else "/out"
os.makedirs(out, exist_ok=True)
sys.path.insert(0, os.path.join(repo, "logs"))
from mc_log_ui.mc_log_ui import read_log  # the repository's own log reader (sets Qt5Agg, offscreen)
import matplotlib.pyplot as plt

flat = sys.argv[3] if len(sys.argv) > 3 else os.path.join(repo, "logs", "2019-02-21_stair_climbing.flat")
tag = os.path.splitext(os.path.basename(flat))[0]
d = read_log(flat)
print("[demo] log: %s, %d entries" % (os.path.basename(flat), len(d)))
robot = "hrp4" if "cop_hrp4_LeftFootCenter_measured_wrench_fz" in d else "jvrc1"
print("[demo] robot: %s" % robot)
# keep only the walking segment (first to last DSP/SSP sample, +-0.6 s), rename robot-specific keys
ph = np.array(d["Executor_Main"])
walk = np.where((ph == "SingleSupport") | (ph == "DoubleSupport"))[0]
if robot != "hrp4" or len(walk) < len(ph):
    pad = int(0.6 / np.median(np.diff(d["t"])))
    sl = slice(max(walk[0] - pad, 0), min(walk[-1] + pad, len(ph)))
    d = {k: v[sl] for k, v in d.items()}
d = {k.replace("_%s_" % robot, "_hrp4_"): v for k, v in d.items()}
t = d["t"] - d["t"][0]
dt = np.median(np.diff(d["t"]))
print("[demo] samples=%d duration=%.2f s dt=%.1f ms" % (len(t), t[-1], 1e3 * dt))

# check every series used by the repo's user plots exists
plots = json.load(open(os.path.join(repo, "logs", "mc_log_ui", "custom_plot.json")))
missing = [k for p in plots for k in p[2] if k not in d]
print("[demo] user plots: %d, series missing in log: %d" % (len(plots), len(missing)))

# phases / steps
phases = d["Executor_Main"]
ss = sum(1 for i in range(1, len(phases)) if phases[i] == "SingleSupport" and phases[i - 1] != "SingleSupport")
ss_time = np.sum(np.array(phases) == "SingleSupport") * dt
print("[demo] single-support phases=%d (%.1f s total, %.2f s each)" % (ss, ss_time, ss_time / max(ss, 1)))
rise = d["realRobot_com_z"][-1] - d["realRobot_com_z"][0]
foot_rise = d["cop_hrp4_LeftFootCenter_surface_pose_tz"][-1] - d["cop_hrp4_LeftFootCenter_surface_pose_tz"][0]
print("[demo] CoM height gain=%.3f m, left-foot height gain=%.3f m (%.1f cm/step over 5 steps)"
      % (rise, foot_rise, 100 * foot_rise / 5))

def stats(name, e):
    e = np.asarray(e)
    print("[demo] %-34s RMS=%6.1f mm  mean|e|=%6.1f mm  max|e|=%6.1f mm" %
          (name, 1e3 * np.sqrt(np.mean(e ** 2)), 1e3 * np.mean(np.abs(e)), 1e3 * np.max(np.abs(e))))
    return np.sqrt(np.mean(e ** 2))

res = {}
for ax in "xy":
    res["dcm_" + ax] = stats("DCM est-des (%s)" % ax, d["realRobot_dcm_" + ax] - d["pendulum_dcm_" + ax])
for ax in "xy":
    res["zmp_dist_" + ax] = stats("ZMP meas-distributed (%s)" % ax, d["realRobot_zmp_" + ax] - d["stabilizer_zmp_" + ax])
for ax in "xy":
    res["zmp_des_" + ax] = stats("ZMP meas-desired (%s)" % ax, d["realRobot_zmp_" + ax] - d["pendulum_zmp_" + ax])
for ax in "xy":
    stats("ZMP distributed-desired (%s)" % ax, d["stabilizer_zmp_" + ax] - d["pendulum_zmp_" + ax])

inside = ((d["realRobot_zmp_x"] >= d["support_xmin"] - 1e-3) & (d["realRobot_zmp_x"] <= d["support_xmax"] + 1e-3) &
          (d["realRobot_zmp_y"] >= d["support_ymin"] - 1e-3) & (d["realRobot_zmp_y"] <= d["support_ymax"] + 1e-3))
print("[demo] measured ZMP inside support bounding box: %.1f %% of samples" % (100 * inside.mean()))
for f in ("Left", "Right"):
    m = d["cop_hrp4_%sFootCenter_measured_wrench_fz" % f]
    tg = d["cop_hrp4_%sFootCenter_target_wrench_fz" % f]
    print("[demo] %-5s foot fz: target mean %.0f N, |meas-target| RMS %.1f N" % (f, tg.mean(), np.sqrt(np.mean((m - tg) ** 2))))
print("[demo] total measured fz mean=%.0f N (robot weight: HRP-4 ~39 kg -> 383 N, JVRC-1 ~62 kg -> 608 N)" %
      np.mean(d["cop_hrp4_LeftFootCenter_measured_wrench_fz"] + d["cop_hrp4_RightFootCenter_measured_wrench_fz"]))
qx, qy = d["rpyIn_x"], d["rpyIn_y"]
tilt = np.degrees(np.arccos(np.clip(1 - 2 * (qx ** 2 + qy ** 2), -1, 1)))
print("[demo] IMU body tilt from vertical: mean %.1f deg, max %.1f deg" % (tilt.mean(), tilt.max()))
mpc_fail = int(np.nanmax(d["mpc_failures"]))
print("[demo] MPC failures during climb: %d" % mpc_fail)

# parameters vs paper (Section IV.B)
g = lambda k: float(d[k][0]) if k in d else float("nan")
print("[demo] gains in log: kp=%g ki=%g kz=%g Ti=%g | Acop=(%g,%g) Adfz=%g Acom=(%g,%g)" % (
    g("stabilizer_lipm_tracking_dcm"), g("stabilizer_lipm_tracking_dcmIntegral"), g("stabilizer_lipm_tracking_zmp"),
    g("stabilizer_integrator_timeConstant"), g("stabilizer_admittance_cop_x"), g("stabilizer_admittance_cop_y"),
    g("stabilizer_admittance_dfz"), g("stabilizer_admittance_com_x"), g("stabilizer_admittance_com_y")))
print("[demo] gains in paper: kp=5 ki=20 kz=2 Ti=20 | Acop=(0.01,0.01) Adfz=0.0001 Acom=(20,10)")
print("[demo] plan in log: SSP=%g s DSP=%g s swing height=%g m CoM height=%g m | paper: SSP 1.4 s, DSP 0.2 s, apex 24 cm" % (
    g("plan_single_support_duration"), g("plan_double_support_duration"), g("plan_swing_height"), g("plan_com_height")))

def ms(k, nz=False):
    if k not in d:
        return "n/a"
    v = d[k]
    if nz:
        v = v[v > 0]
    return "%.2f +- %.2f ms" % (v.mean(), v.std())
print("[demo] timings (%s)" % ("HRP-4 onboard PC" if robot == "hrp4" else "this host, simulation") + ": ControllerRun %s, IK SolverBuildAndSolve %s, Stabilizer %s, MPC %s (n=%d)" % (
    ms("perf_ControllerRun"), ms("perf_SolverBuildAndSolve"), ms("perf_Stabilizer"), ms("perf_MPC", True), int((d["perf_MPC"] > 0).sum()) if "perf_MPC" in d else 0))
print("[demo] paper: cycle 1.0+-0.4 ms, IK QP 0.4+-0.1 ms, wrench QP 0.3+-0.1 ms, MPC 0.3+-0.1 ms")

# figures (paper Fig. 4 / Fig. 5 analogues)
fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(t, d["pendulum_dcm_x"], "b--", label="Desired Sagittal DCM")
ax.plot(t, d["realRobot_dcm_x"], "b", label="Estimated Sagittal DCM")
ax.plot(t, d["pendulum_dcm_y"], "r--", label="Desired Lateral DCM")
ax.plot(t, d["realRobot_dcm_y"], "r", label="Estimated Lateral DCM")
ax.set_xlabel("Time (s)"); ax.set_ylabel("Coordinate (m)"); ax.legend(fontsize=7); ax.set_title("Fig. 4 analogue: DCM tracking")
fig.tight_layout(); fig.savefig(os.path.join(out, tag + "_fig4_dcm_tracking.png"), dpi=120)
fig, ax = plt.subplots(figsize=(8, 4))
for a, c, n in (("x", "b", "Sagittal"), ("y", "r", "Lateral")):
    ax.plot(t, d["pendulum_zmp_" + a], c + "--", label="Desired %s ZMP" % n)
    ax.plot(t, d["stabilizer_zmp_" + a], c + ":", label="Distributed %s ZMP" % n)
    ax.plot(t, d["realRobot_zmp_" + a], c, lw=0.8, label="Measured %s ZMP" % n)
ax.set_xlabel("Time (s)"); ax.set_ylabel("Coordinate (m)"); ax.legend(fontsize=7); ax.set_title("Fig. 5 analogue: ZMP tracking")
fig.tight_layout(); fig.savefig(os.path.join(out, tag + "_fig5_zmp_tracking.png"), dpi=120)
fig, axs = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
for k in plots[3][2]:
    axs[0].plot(t, d[k], label=k.replace("cop_hrp4_", ""))
axs[0].set_ylabel("fz (N)"); axs[0].legend(fontsize=6); axs[0].set_title("Foot force both / Swing foot Z (repo user plots)")
for k in plots[16][2]:
    axs[1].plot(t, d[k], label=k.replace("cop_hrp4_", ""))
axs[1].set_ylabel("z (m)"); axs[1].set_xlabel("Time (s)"); axs[1].legend(fontsize=6)
fig.tight_layout(); fig.savefig(os.path.join(out, tag + "_forces_swingfoot.png"), dpi=120)
print("[demo] wrote figures to %s: %s" % (out, ", ".join(sorted(f for f in os.listdir(out) if f.startswith(tag) and f.endswith(".png")))))

stairs = np.nanmax(d["support_zmax"]) > 0.3
print("[demo] scenario: %s" % ("staircase (expect 10 steps, ~0.9 m rise)" if stairs else "flat floor (expect >= 4 steps)"))
ok = (not missing and ((ss == 10 and rise > 0.85) if stairs else (ss >= 4 and abs(rise) < 0.05)) and mpc_fail == 0 and tilt.max() < 30 and inside.mean() > 0.9
      and max(res["dcm_x"], res["dcm_y"]) < 0.05 and max(res["zmp_dist_x"], res["zmp_dist_y"]) < 0.05)
print("[demo] RESULT: %s" % ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
