#!/usr/bin/env bash
# Nightly MySQL dump for Machine A (or the one-VM stack). Keeps 14 days locally and, if BACKUP_REMOTE is set,
# copies each dump off the machine (rsync over SSH, for example user@backup-host:/backups/codeprince/).
#   crontab -e:   30 2 * * *  cd ~/codeprince && BACKUP_REMOTE=user@host:/path/ bash deploy/backup-mysql.sh
# During a lab or exam day, run it more often (for example hourly). A backup only counts once you have restored it:
#   gunzip -c backups/codeprince-YYYYMMDD-HHMM.sql.gz | docker compose -f $COMPOSE_FILE --env-file .env.production exec -T mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"'
set -euo pipefail
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.app.yml}"      # use docker-compose.prod.yml on a single VM
OUT_DIR="${OUT_DIR:-backups}"
STAMP="$(date +%Y%m%d-%H%M)"
mkdir -p "$OUT_DIR"
FILE="$OUT_DIR/codeprince-$STAMP.sql.gz"

docker compose -f "$COMPOSE_FILE" --env-file .env.production exec -T mysql \
  sh -c 'mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction --routines "$MYSQL_DATABASE"' | gzip > "$FILE"

# Refuse to keep an empty dump (a failed mysqldump still leaves a tiny gzip file).
if [ "$(stat -c %s "$FILE")" -lt 1024 ]; then echo "backup looks empty: $FILE" >&2; rm -f "$FILE"; exit 1; fi

find "$OUT_DIR" -name 'codeprince-*.sql.gz' -mtime +14 -delete
if [ -n "${BACKUP_REMOTE:-}" ]; then rsync -a "$FILE" "$BACKUP_REMOTE"
else echo "WARNING: BACKUP_REMOTE is not set; this dump lives on the same machine as the database and will not survive its loss." >&2; fi
echo "backup written: $FILE"
