# Operations runbook

Run the commands from `q3_deploy/`. The smoke test requires `curl` and `jq` on the host.

## Start and verify

On a fresh checkout, copy `.env.example` to `.env`. Keep the Compose service names in the database, OCR, and onboarding URLs. Keep `.env` out of Git.

```bash
cp .env.example .env
docker compose config --quiet
docker compose up --build
```

In a second terminal, run `docker compose ps`, then `curl -fsS http://127.0.0.1:8080/api/ready`. Expect `{"status":"ready"}`. Run `bash scripts/smoke_test.sh` and check for `Smoke passed` and a delivery receipt.

## Read logs and diagnose OCR

Run `docker compose logs --tail=100 nginx api mongo mock_ocr mock_onboarding`. Add `-f` to follow logs.

```bash
docker compose exec -T mock_ocr python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:9100/online", timeout=3).read().decode())'

curl -fsS "http://127.0.0.1:8080/api/batches/$batch_id/cases?status=ocr_failed&page_size=20" |
  jq '.items[] | {case_id, image_ref, ocr_error, ocr_attempts}'
```

Set `batch_id` to the affected batch ID. Expect `{"online": true}` from the mock. After a service interruption, call `POST /api/batches/{batch_id}/process` again to process cases still `pending`. Cases already marked `ocr_failed` are terminal in this implementation. For an unreadable scan, correct the image reference before importing the affected case again.

## Back up and restore

Set `BACKUP_DIR` to an absolute host path and run `bash scripts/backup.sh` with the stack running. The script keeps the seven newest archives. Pause application writes during the backup if you need a consistent comparison across collections.

Set `archive` to the absolute path of the archive you selected. Restore it into a fresh database first.

```bash
db_name=$(docker compose exec -T api printenv MONGODB_DATABASE)
restore_db="q3_restore_$(date -u +%Y%m%dT%H%M%SZ)"
docker compose exec -T mongo mongorestore --archive --gzip \
  --nsInclude="$db_name.*" --nsFrom="$db_name.*" --nsTo="$restore_db.*" \
  < "$archive"

docker compose exec -T mongo mongosh --quiet "$restore_db" --eval \
  'printjson({batches: db.batches.countDocuments(), cases: db.cases.countDocuments(), exports: db.exports.countDocuments()})'
```

Check for zero restore failures and compare counts, a known batch, and its receipt with the backup evidence. For an application cutover, pause writes, set `MONGODB_DATABASE` in `.env` to the verified restore database, and recreate API and nginx with `docker compose up -d --force-recreate api nginx`. Check `/api/ready` and retrieve a known restored batch. The restore drill verified the isolated database; application cutover has not been exercised.