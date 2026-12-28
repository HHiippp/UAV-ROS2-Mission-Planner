#!/usr/bin/env bash
set -e
cd "$(dirname "${BASH_SOURCE[0]}")"
/usr/bin/python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
printf '\nĐã cài xong. Chạy: bash start-web.sh\n'
