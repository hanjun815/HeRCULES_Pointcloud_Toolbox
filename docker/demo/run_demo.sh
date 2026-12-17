#!/usr/bin/env bash
# Headless demo of the HeRCULES Pointcloud Toolbox; see docker/demo/run_demo.py.
# A private Xvfb server provides an X display for Open3D's GLFW window
# (rendered by Mesa llvmpipe). xvfb-run is not used: as PID 1 it hangs waiting
# for Xvfb's ready signal.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [ -z "${DISPLAY:-}" ] && [ "${DEMO_XVFB:-1}" = "1" ]; then
    Xvfb :42 -screen 0 1280x960x24 -nolisten tcp >/dev/null 2>&1 &
    xvfb_pid=$!
    trap 'kill "$xvfb_pid" 2>/dev/null || true' EXIT
    export DISPLAY=:42
    for _ in $(seq 50); do
        [ -e /tmp/.X11-unix/X42 ] && break
        sleep 0.1
    done
fi
python3 docker/demo/run_demo.py "$@"
