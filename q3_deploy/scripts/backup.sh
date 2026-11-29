#!/usr/bin/env bash
set -euo pipefail
umask 077

cd "$(dirname "${BASH_SOURCE[0]}")/.."

backup_dir=${BACKUP_DIR:?Set BACKUP_DIR to an absolute backup directory}
mkdir -p "$backup_dir"

db_name=$(docker compose exec -T api printenv MONGODB_DATABASE)
stamp=$(date -u +%Y%m%dT%H%M%SZ)
tmp=$(mktemp "$backup_dir/.mongo-$stamp.XXXXXX")
trap 'rm -f "$tmp"' EXIT

docker compose exec -T mongo \
  mongodump --db "$db_name" --archive --gzip > "$tmp"

test -s "$tmp"
suffix=${tmp##*.}
archive="$backup_dir/mongo-$stamp-$suffix.archive.gz"
mv "$tmp" "$archive"

shopt -s nullglob
backups=("$backup_dir"/mongo-*.archive.gz)
excess=$((${#backups[@]} - 7))
for ((i = 0; i < excess; i++)); do
  rm -f "${backups[i]}"
done

printf 'Backup saved: %s\n' "$archive"