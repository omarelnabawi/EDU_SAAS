#!/bin/sh
# Container startup: schema first, optional demo seed, then the server.
set -e

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "[entrypoint] alembic upgrade head"
  alembic upgrade head
fi

if [ "${SEED_DEMO_DATA:-true}" = "true" ]; then
  echo "[entrypoint] seeding demo data (idempotent)"
  python -m scripts.seed
fi

echo "[entrypoint] starting: $*"
exec "$@"
