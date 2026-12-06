# Replication image for stephane-caron/lipm_walking_controller (ICRA 2019, HRP-4 stair climbing).
# Part 1: headless analysis of the bundled HRP-4 hardware log (Airbus staircase, 2019-02-21)
# with the repository's own mc_log_ui reader; reproduces paper Fig. 4/5 as PNGs + metrics.
#
#   docker build --progress=plain -t osrr/stephane-caron__lipm_walking_controller:demo .
#   docker run --rm --cpus=3 --name osrr_lipm -v $PWD/docker/out:/out \
#       osrr/stephane-caron__lipm_walking_controller:demo
#   -> prints metrics and "[demo] RESULT: PASS|FAIL"; figures in docker/out/
#
# Part 2 (controller in Choreonoid simulation with JVRC-1) uses the author's prebuilt image,
# see docker/Dockerfile.sim and docker/run_sim.sh.
FROM ubuntu:20.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-numpy python3-matplotlib python3-pyqt5 xvfb xauth \
    && rm -rf /var/lib/apt/lists/*
COPY logs /repo/logs
COPY etc /repo/etc
COPY docker/analyze_logs.py docker/run_demo.sh /repo/docker/
ENV XDG_RUNTIME_DIR=/tmp/xdg
RUN mkdir -m 700 /tmp/xdg
WORKDIR /repo
CMD ["/repo/docker/run_demo.sh"]
