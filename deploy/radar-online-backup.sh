#!/usr/bin/env bash
# Daily backup of radar-online's SQLite database, run by cron on the VPS (CHORE-011/012):
#   15 3 * * * ~/marvinlerouge.dev/radar-online/compose/radar-online-backup.sh >> ~/marvinlerouge.dev/radar-online/backups/backup.log 2>&1
# Writes a consistent copy inside the volume, then mirrors it outside the container.
set -euo pipefail

root="${RADAR_ONLINE_ROOT:-$HOME/marvinlerouge.dev/radar-online}"
compose=(docker compose -f "$root/compose/docker-compose.prod.yml")
mkdir -p "$root/backups"

"${compose[@]}" exec -T radar-online radar-online backup /data/backups --keep 14
# Mirror the in-volume backups (already rotated to 14) to the host folder, dropping older copies.
"${compose[@]}" cp radar-online:/data/backups/. "$root/backups/"
find "$root/backups" -name 'radar-online-*.db' -type f | sort | head -n -14 | xargs -r rm --
echo "$(date -u +%FT%TZ) backup ok"
