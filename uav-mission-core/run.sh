#!/usr/bin/env bash
set -e
source /opt/ros/humble/setup.bash
source "$HOME/ardu_ws/install/setup.bash"
cd "$(dirname "${BASH_SOURCE[0]}")"
exec /usr/bin/python3 run_mission.py "$@"
