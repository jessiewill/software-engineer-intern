#!/usr/bin/env bash
# Drives one batch end-to-end through nginx:
# upload -> process -> review -> export -> deliver, printing each step.
# `bash scripts/smoke_test.sh` must pass right after a clean
# `docker compose up --build`.
set -euo pipefail
BASE=${BASE:-http://localhost:8080}
# case through both stages, export, then print the batch counts.

CSV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../data/account_applications.csv"

request() {
  curl --fail-with-body --silent --show-error \
    --connect-timeout 3 --max-time 35 "$@"
}

echo "1. Check readiness and upload sample CSV"
request "$BASE/api/ready" | jq -e '.status == "ready"' >/dev/null
batch=$(request -F "file=@$CSV" "$BASE/api/batches")
batch_id=$(jq -er '.batch_id' <<<"$batch")
jq -e '.accepted_count == 43 and .rejected_count == 7' <<<"$batch" >/dev/null
jq '{batch_id, accepted_count, rejected_count}' <<<"$batch"
batch_url="$BASE/api/batches/$batch_id"

echo "2. Trigger OCR and wait for all cases to finish"
request -X POST "$batch_url/process" >/dev/null
deadline=$((SECONDS + 540))
while true; do
  details=$(request "$batch_url")
  pending=$(jq -er '.status_counts.pending' <<<"$details")
  if [[ "$pending" == 0 ]]; then
    break
  fi
  if (( SECONDS >= deadline )); then
    echo "OCR timed out for batch $batch_id ($pending pending)" >&2
    exit 1
  fi
  sleep 2
done
jq -e '.status_counts | .ocr_done > 0 and .ocr_failed > 0
       and (.ocr_done + .ocr_failed == 43)' <<<"$details" >/dev/null
jq '.status_counts' <<<"$details"

echo "3. Approve one OCR-successful case at both review stages"
cases=$(request "$batch_url/cases?status=ocr_done&page_size=1")
case_id=$(jq -er '.items[0].case_id' <<<"$cases")
for stage in 1 2; do
  review=$(request -H 'Content-Type: application/json' \
    -d "{\"stage\":$stage,\"decision\":\"approve\"}" \
    "$BASE/api/cases/$case_id/review")
  jq -e --arg expected "stage${stage}_approved" \
    '.status == $expected' <<<"$review" >/dev/null
  echo "Stage $stage approved: $case_id"
done

echo "4. Export and confirm delivery"
export_result=$(request -X POST "$batch_url/export")
export_id=$(jq -er '.export_id' <<<"$export_result")
export_url="$batch_url/exports/$export_id"

if [[ "$(jq -er '.delivery_status' <<<"$export_result")" == pending ]]; then
  echo "Retrying delivery for the same export: $export_id"
  request -X POST "$export_url/deliver" >/dev/null
fi

result=$(request "$export_url")
jq -e '.case_count == 1
       and .delivery_status == "delivered"
       and (.receipt.delivery_id | type == "string")' <<<"$result" >/dev/null
jq '{export_id, case_count, delivery_status, receipt}' <<<"$result"

details=$(request "$batch_url")
jq -e '.status_counts.exported == 1
       and .status_counts.stage2_approved == 0' <<<"$details" >/dev/null
jq '.status_counts' <<<"$details"
echo "Smoke passed: $batch_id"