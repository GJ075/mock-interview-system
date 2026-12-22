#!/bin/sh
set -eu

alembic upgrade head

if [ "${SEED_DEMO_ACCOUNTS:-false}" = "true" ]; then
  python -m app.scripts.seed_users
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
