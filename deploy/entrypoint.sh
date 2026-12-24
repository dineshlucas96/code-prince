#!/bin/sh
set -e
cd /app

# Only the web container migrates; the queue worker just waits for the schema.
if [ "$RUN_MIGRATIONS" = "1" ]; then
  # MySQL needs ~30s on first start: retry instead of crash-looping
  i=0
  until php artisan migrate --force; do
    i=$((i+1)); [ "$i" -ge 30 ] && { echo "database never became ready"; exit 1; }
    echo "waiting for database ($i/30)..."; sleep 3
  done
  php artisan db:seed --class=DifficultySeeder --force || true
fi

php artisan config:cache
php artisan view:cache      # (route:cache is skipped: routes/web.php still has closure routes)
exec "$@"
