#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="$(cd "$(dirname "$0")" && pwd)/backups"
mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="$BACKUP_DIR/vinai_${STAMP}.sql.gz"

docker exec vinai-postgres-prod pg_dump -U "${POSTGRES_USER:-vinai}" "${POSTGRES_DB:-vinai}" | gzip > "$OUT_FILE"
find "$BACKUP_DIR" -name "vinai_*.sql.gz" -mtime +14 -delete
echo "Backup saved: $OUT_FILE"
