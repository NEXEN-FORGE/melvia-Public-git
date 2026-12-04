#!/usr/bin/env sh
set -eu

# The managed image can start a fresh Pod with an empty /app/public directory.
# Build the manifest and compressed files before Gunicorn starts serving requests.
python manage.py collectstatic --noinput

exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --worker-class gthread \
  --workers "${WEB_CONCURRENCY:-5}" \
  --threads "${GUNICORN_THREADS:-2}" \
  --timeout "${GUNICORN_TIMEOUT:-45}" \
  --graceful-timeout 30 \
  --keep-alive 5 \
  --max-requests 1000 \
  --max-requests-jitter 100 \
  --preload \
  --worker-tmp-dir /dev/shm
