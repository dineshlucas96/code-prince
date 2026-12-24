#!/bin/sh
set -e
cd /app

# Only the web container creates the tables; the queue workers just wait for the schema.
if [ "$RUN_MIGRATIONS" = "1" ]; then
  # MySQL needs ~30s on first start: retry instead of crash-looping
  i=0
  until python -m backend.manage migrate; do
    i=$((i+1)); [ "$i" -ge 30 ] && { echo "database never became ready"; exit 1; }
    echo "waiting for database ($i/30)..."; sleep 3
  done
fi

exec "$@"
