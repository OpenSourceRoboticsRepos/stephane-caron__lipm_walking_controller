# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`lipm_walking_controller` (v1.6, archived "as of 2019") is the mc_rtc FSM controller used for the
ICRA 2019 paper *Stair Climbing Stabilization of the HRP-4 Humanoid Robot using Whole-body Admittance
Control* (S. Caron et al.). It walks / climbs stairs with a linear-inverted-pendulum (LIPM) pattern from
linear MPC (copra), DCM feedback control (proportional + integral + ZMP terms), a wrench-distribution QP,
and whole-body admittance control (foot CoP admittance, foot force difference control with vertical
drift compensation, CoM admittance) on top of a Tasks/mc_rtc QP inverse-kinematics solver.
Target stack: Ubuntu 14.04/16.04, ROS Indigo/Kinetic, mc_rtc 1.0 (2019 API), C++14.
The HRP-4 model is not public; the JVRC-1 model is used in simulation (Choreonoid + hrpsys MCControl).

## Build (native, 2019 stack)

catkin package; needs ROS, copra, mc_rtc 1.0 (SpaceVecAlg, RBDyn, Tasks, eigen-qld/quadprog, sch-core,
mc_rbdyn_urdf) and the `cmake/` submodule (jrl-cmakemodules). It does **not** build against current
mc_rtc (API changed); use the author's Docker image or the jrl-umi3218 fork for modern mc_rtc.

```bash
catkin_make -DCMAKE_BUILD_TYPE=Release   # inside a catkin workspace, installs the controller + etc/LIPMWalking.conf
```

## Run

- `lipm_walking --floor|--staircase` (in the author's image): roscore + Choreonoid `sim_mc.cnoid` /
  `comanoid_airbus_staircase.cnoid` (hrpsys samples JVRC1) + RViz panel (`launch/display.launch`).
  Walking is started from the GUI: "Start standing" then "Start walking" (Walking/Main).
- `python ./logs/display_logs.py`: mc_log_ui (PyQt5) on the bundled HRP-4 log
  `logs/2019-02-21_stair_climbing.flat` (Airbus Saint-Nazaire staircase, 17.5 s, 200 Hz, 789 entries);
  "User plots" from `logs/mc_log_ui/custom_plot.json` (Tracking DCM-ZMP X/Y, Foot force both, Swing foot Z).

## Architecture

- `src/Controller.cpp`: mc_rtc FSM controller (`LIPMWalking`), robot model config, plans (`plans.<robot>.*`
  in `etc/LIPMWalking.conf.cmake`; `initial_plan` selects one, e.g. `comanoid_airbus_staircase`), logging.
- `src/states/`: `Initial` -> `Standing` -> `DoubleSupport` <-> `SingleSupport` FSM states.
- `src/ModelPredictiveControl.cpp` (copra LMPC CoM/ZMP), `Preview.cpp`, `Pendulum.cpp` (LIPM reference),
  `Stabilizer.cpp` (DCM feedback, wrench distribution QP, CoP / foot-force-difference / CoM admittance),
  `SwingFoot.cpp`, `FootstepPlan.cpp`, `PlanInterpolator.cpp` (hpp-spline), `FloatingBaseObserver.cpp`,
  `NetWrenchObserver.cpp`.
- `logs/mc_log_ui/`: copy of mc_rtc's Python log GUI; `read_log()`/`read_flat()` read `.flat` logs.

## Docker (replication, untracked files)

- `Dockerfile` (ubuntu:20.04, ~0.5 GB): headless analysis of the bundled HRP-4 log with the repo's own
  `read_log`, reproduces paper Fig. 4/5 as PNGs + metrics (`docker/analyze_logs.py`, `docker/run_demo.sh`,
  Xvfb because mc_log_ui forces the Qt5Agg backend). Prints `[demo] RESULT: PASS|FAIL`.
  ```bash
  docker build --progress=plain -t osrr/stephane-caron__lipm_walking_controller:demo .
  docker run --rm --cpus=3 -v $PWD/docker/out:/out osrr/stephane-caron__lipm_walking_controller:demo
  docker run --rm --cpus=3 -v $PWD/docker/out:/out osrr/stephane-caron__lipm_walking_controller:demo /repo/docker/run_demo.sh /out/sim_staircase.flat
  ```
- `docker/Dockerfile.sim`: layered on the author's image `stephanecaron/lipm_walking_controller:1.6`
  (schema-1 manifest: fetch with skopeo + `docker load`, see header). Adds Xvfb and `docker/gui_clicker.cpp`
  (mc_rtc ControllerClient that presses "Start standing"/"Start walking"); `docker/run_sim.sh
  [--staircase|--floor] [wall_s]` runs Choreonoid headless with JVRC-1 (ROS master on port 11568), stops
  when the plan is done and converts the mc_rtc log to `/out/sim_<scenario>.flat`.

<!-- osrr-prebuilt-image -->
- Prebuilt image (instead of building): the fork's GitHub Actions workflow (`.github/workflows/osrr-docker.yml`)
  builds this Dockerfile on every push to `osrr-replication` and publishes it as a public package (linux/amd64):
  `docker pull ghcr.io/opensourceroboticsrepos/stephane-caron__lipm_walking_controller:demo`
  `docker tag ghcr.io/opensourceroboticsrepos/stephane-caron__lipm_walking_controller:demo osrr/stephane-caron__lipm_walking_controller:demo`
  then use the same `docker run` command as above. The demo itself still runs locally (data/GPU as noted above).
