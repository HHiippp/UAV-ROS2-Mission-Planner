#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sudo apt update
sudo apt install -y postgresql postgresql-client
sudo service postgresql start
login="$(id -un)"
if ! sudo -u postgres psql -XAt -c "SELECT rolname FROM pg_roles" | grep -Fx "$login" >/dev/null; then
  sudo -u postgres createuser --login "$login"
fi
if ! sudo -u postgres psql -XAt -c "SELECT datname FROM pg_database" | grep -Fx flightdeck >/dev/null; then
  sudo -u postgres createdb --owner="$login" flightdeck
fi
if [ ! -x .venv/bin/python ]; then bash setup.sh; fi
.venv/bin/python -m pip install 'psycopg[binary]>=3.1,<4' 'httpx>=0.27,<0.29'
export FLIGHTDECK_DSN=dbname=flightdeck
.venv/bin/python -m webapp.check_database
.venv/bin/python -m webapp.database
touch .postgres-enabled
