#!/bin/sh
# Start a virtual X server (matplotlib Qt5Agg backend forced by mc_log_ui needs a display) and run the log analysis.
Xvfb :99 -screen 0 1600x1000x24 -nolisten tcp >/dev/null 2>&1 &
XPID=$!
export DISPLAY=:99
sleep 1
python3 /repo/docker/analyze_logs.py /repo /out "$@"
rc=$?
kill $XPID 2>/dev/null
exit $rc
