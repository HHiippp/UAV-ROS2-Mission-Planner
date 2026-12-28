#!/usr/bin/env bash
set -e
cd "$(dirname "${BASH_SOURCE[0]}")"
source /opt/ros/humble/setup.bash
source "$HOME/ardu_ws/install/setup.bash"
if [ ! -x .venv/bin/python ]; then
  echo 'Chạy bash setup.sh trước.'
  exit 1
fi
.venv/bin/python -c 'import rclpy, ardupilot_msgs, fastapi, uvicorn'
echo 'Mở trình duyệt Windows: http://localhost:8000'
echo 'Một worker duy nhất. Không chạy nhiệm vụ CLI đồng thời.'
if [ -f .postgres-enabled ]; then
  export FLIGHTDECK_DSN="${FLIGHTDECK_DSN:-dbname=flightdeck}"
  .venv/bin/python -m webapp.database
fi
exec .venv/bin/python -m uvicorn webapp.app:app --host 127.0.0.1 --port 8000 --workers 1
