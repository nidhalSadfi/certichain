#!/bin/sh
# Database tables, then the blockchain, then the website.
set -e
rm -f "$DEPLOYMENT_FILE"
python backend/manage.py migrate --noinput
# The chain stops itself when it cannot save a block. It then starts again from what was saved.
(while true; do node hosting/chain.js || true; sleep 2; done) &
while [ ! -f "$DEPLOYMENT_FILE" ]; do sleep 0.5; done
exec gunicorn config.wsgi --chdir backend --bind "0.0.0.0:${PORT:-10000}" --workers 1 --threads 6 --timeout 120 \
  --worker-tmp-dir /dev/shm --access-logfile -
