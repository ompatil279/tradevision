#!/bin/sh
set -eu
# Only upgrade. Downgrade tests belong on an empty throwaway database.
: "${DATABASE_URL:?Set DATABASE_URL}"
: "${REDIS_URL:?Set REDIS_URL}"
: "${TV_TEST_DB:?Set TV_TEST_DB=1 on a disposable database}"
test "$TV_TEST_DB" = 1
alembic -c backend/alembic.ini upgrade head
alembic -c backend/alembic.ini check
python -m pytest -q

