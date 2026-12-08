#!/bin/bash
# Nightly dump of the neuintern database; keeps 14 days. Runs as root (socket auth).
set -euo pipefail
DIR=/var/backups/neuintern
mkdir -p "$DIR"; chmod 700 "$DIR"
OUT="$DIR/neuintern-$(date +%F-%H%M).sql.gz"
mysqldump --single-transaction --routines neuintern | gzip > "$OUT"
find "$DIR" -name 'neuintern-*.sql.gz' -mtime +14 -delete
echo "backup written: $OUT"
