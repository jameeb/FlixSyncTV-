#!/usr/bin/env bash
# CreatorOne/FlixSyncTV scheduled encrypted backup.
# Repo password + this script's env come from OpenBao at runtime (not stored here).
# RESTIC_REPOSITORY points at SEPARATE storage on his OWN hardware, never the same disk.
set -euo pipefail
: "${RESTIC_REPOSITORY:?set from OpenBao}"       # his own hardware: a second internal disk (/mnt/backup/restic), his NAS over SFTP (sftp:backup@nas:/restic), or an external/USB drive
: "${RESTIC_PASSWORD:?set from OpenBao}"
BACKUP_PATHS=(/srv/flixsynctv/data /srv/creatorone/state /var/lib/mongo-dumps /etc/creatorone)
restic snapshots >/dev/null 2>&1 || restic init
restic backup "${BACKUP_PATHS[@]}" --tag scheduled --host creatorone-prod
# retention: 7 daily, 4 weekly, 6 monthly; prune old data
restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune
# integrity: structure every run, full data read weekly (Sunday)
if [ "$(date +%u)" = "7" ]; then restic check --read-data; else restic check; fi
