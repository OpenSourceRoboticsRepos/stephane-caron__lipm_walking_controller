#!/bin/bash
# Headless Choreonoid + mc_rtc run of the LIPM walking controller with the JVRC-1 model.
# Usage (inside osrr/...:sim): run_sim.sh [--staircase|--floor] [SIM_WALL_TIMEOUT_S]
SCEN=${1:---staircase}
WALL=${2:-900}
OUT=${OUT:-/out}
mkdir -p $OUT
if [[ $SCEN == --floor ]]; then PROJECT=sim_mc.cnoid; PLAN=custom_forward; NSS=10
else PROJECT=comanoid_airbus_staircase.cnoid; PLAN=comanoid_airbus_staircase; NSS=10; fi
source /opt/ros/kinetic/setup.bash
source ~/catkin_ws/devel/setup.bash
export LD_LIBRARY_PATH=${LD_LIBRARY_PATH}:/usr/local/lib:/usr/local/lib/mc_controller
export ROS_MASTER_URI=http://localhost:${ROS_PORT:-11568}
# select the footstep plan at start-up (runtime copy of the user config; repo files untouched)
sed -i "s/\"initial_plan\": \"[a-z_]*\"/\"initial_plan\": \"$PLAN\"/" ~/.config/mc_rtc/controllers/LIPMWalking.conf
grep -m1 initial_plan ~/.config/mc_rtc/controllers/LIPMWalking.conf
rm -f /tmp/mc-control-LIPMWalking-*.bin
Xvfb :99 -screen 0 1280x1024x24 -nolisten tcp >/dev/null 2>&1 & export DISPLAY=:99
roscore -p ${ROS_PORT:-11568} > /tmp/roscore.log 2>&1 &
sudo reset-omninames > /tmp/omni.log 2>&1
sleep 2
cd /usr/local/share/hrpsys/samples/JVRC1
choreonoid --start-simulation $PROJECT > $OUT/choreonoid_${SCEN#--}.log 2>&1 &
CPID=$!
(/usr/local/bin/gui_clicker /tmp/mc_rtc 600 2>&1 | grep -a --line-buffered "\[clicker\]") &
KPID=$!
# wait until the controller has finished the footstep plan (second "Starting state Standing"),
# or the wall-time budget is reached, or choreonoid exits
LOG=$OUT/choreonoid_${SCEN#--}.log
T0=$(date +%s)
while kill -0 $CPID 2>/dev/null; do
  sleep 2
  if [ "$(grep -c 'Starting state Standing' $LOG)" -ge 2 ]; then sleep 3; echo "[sim] footstep plan completed after $(( $(date +%s) - T0 )) s wall time"; break; fi
  [ $(( $(date +%s) - T0 )) -ge $WALL ] && { echo "[sim] wall-time budget reached ($WALL s)"; break; }
done
echo "[sim] SingleSupport phases: $(grep -c 'Starting state SingleSupport' $LOG), DoubleSupport phases: $(grep -c 'Starting state DoubleSupport' $LOG)"
kill $KPID 2>/dev/null
kill -INT $CPID 2>/dev/null; sleep 3; kill -9 $CPID 2>/dev/null
pkill -f roscore; pkill -f rosmaster
BIN=$(ls -t /tmp/mc-control-LIPMWalking-*.bin 2>/dev/null | head -1)
echo "[sim] mc_rtc log: $BIN"
[ -n "$BIN" ] && mc_bin_to_flat $BIN $OUT/sim_${SCEN#--}.flat && ls -la $OUT/sim_${SCEN#--}.flat
