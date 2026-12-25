#!/usr/bin/env bash
set -euo pipefail
TASK_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$TASK_ROOT"
umask 077
mkdir -p .backups
BACKUP_PATH="${1:-.backups/careerflow-$(date +%Y%m%d-%H%M%S).dump}"
bash scripts/compose.sh exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "$BACKUP_PATH"
bash scripts/compose.sh exec -T db pg_restore --list < "$BACKUP_PATH" >/dev/null
echo "Backup ready: $BACKUP_PATH"
