# Implementation reflection

Complete each section before submission. Replace bracketed prompts with decisions, measurements, or evidence. Use `Not completed` or `Not measured` where applicable, and explain the gap.

## 1. Design decisions

| Decision | Rationale |
|---|---|
| Database | I chose MongoDB with PyMongo because a case document can hold the original application, OCR fields, and review records together. Batch creation and case insertion use one transaction so a batch cannot be committed with only some of its cases. The local MongoDB instance uses a replica set to support that transaction. |
| Background OCR processing | `POST /api/batches/{id}/process` schedules a synchronous FastAPI background task and returns 202 without waiting for OCR to finish. The task processes pending cases sequentially in a thread pool, and staff can poll batch status counts. This keeps the request short without introducing a separate queue. Tasks live in the API process, so after an interruption staff trigger processing again. The task selects only pending cases and writes the OCR fields and terminal status in one conditional update. |
| Review state machine | `q1_api/app/transitions.py` centralizes legal transitions in a map keyed by current state, review stage, and decision. The service uses the expected state in its update filter to protect against concurrent changes. |
| Delivery idempotency key | The key is `export:{export_id}`. The export ID identifies the persisted CSV, so retries reuse the same key and stored file while a distinct export gets a distinct key. |

## 2. Mock observations and retry configuration

| Item | Measurement or decision |
|---|---|
| Observed OCR failure rates | Not measured. Record the mock configuration and sample size, count outcomes per request attempt using `GET /debug/requests`, and report final case outcomes separately. |
| OCR timeout | 1 second for connection and 3 seconds for other HTTP phases. These initial development values bound waits on the local mock. A measurement-based rationale is outstanding. |
| Retry limit | At most three attempts for HTTP 500, network errors, and timeouts, with backoff of 0.5 and 1 second. Unreadable images fail immediately. |
| Exhausted retries | Persist `ocr_failed`, `ocr_error`, and `ocr_attempts`. Staff can filter the batch case list by `ocr_failed` to inspect the reason. Re-triggering processing picks up only pending cases. |

## 3. Verification evidence

Provide command output, excerpts, or links to artifacts for each check.

### OCR recovery

A fresh Compose stack ran two batches with the same 10 images. The OCR mock used seed 42, no HTTP 500 injection, and a 0.35 probability of a 2.5-second response delay. I stopped only the API with SIGKILL, restarted it, captured the stored cases, and triggered OCR again. The recorded comparison matched each case by case reference and compared the stored status and OCR fields.

```json
{
  "clean_batch": "61ca4e20-348b-4bd5-becd-48e4ae1ad38d",
  "interrupted_batch": "ce50b06a-adb5-4b1f-bb81-3740c5ac12f5",
  "before_stop": {
    "ocr_done": 2,
    "pending": 8
  },
  "clean_final": {
    "ocr_done": 10
  },
  "recovered_final": {
    "ocr_done": 10
  },
  "fields_and_status_match": true,
  "resumed_only_pending": true,
  "resumed_request_count": 8
}
```

Selected `GET /debug/requests` records before and after the restart trigger:

```json
{
  "before": [
    {
      "seq": 11,
      "case_id": "069b4daa-04fe-486b-9c48-5e480b0993b9",
      "image_ref": "recovery_0.jpg",
      "outcome": "hang"
    },
    {
      "seq": 12,
      "case_id": "0f070763-38d2-470f-ba0e-8a7e8e563a8c",
      "image_ref": "recovery_6.jpg",
      "outcome": "ok"
    },
    {
      "seq": 13,
      "case_id": "15c1690b-60a7-4291-9122-11f3d833fee9",
      "image_ref": "recovery_2.jpg",
      "outcome": "hang"
    }
  ],
  "after": [
    {
      "case_id": "15c1690b-60a7-4291-9122-11f3d833fee9",
      "image_ref": "recovery_2.jpg",
      "outcome": "hang",
      "seq": 14,
      "ts": 1795966425.403
    },
    {
      "case_id": "173aef45-8385-4dd0-aad7-fa3f140290b6",
      "image_ref": "recovery_4.jpg",
      "outcome": "ok",
      "seq": 15,
      "ts": 1795966427.91
    }
  ]
}
```

### Account-opening submission

The smoke run imported a batch, ran OCR, approved one case at both stages, exported it, and delivered it. The mock recorded ingestion before delaying the initial response by 10 seconds. The export response and the matching `GET /debug/deliveries` record show the retry and single ingestion:

```json
{
  "export": {
    "case_count": 1,
    "delivery_status": "delivered",
    "export_id": "2bcfffcc-97b3-49a3-a803-a7f6cedef60d",
    "receipt": {
      "attempts": 2,
      "deduplicated": true,
      "delivery_id": "DLV-0001",
      "file_name": "export-2bcfffcc-97b3-49a3-a803-a7f6cedef60d.csv",
      "idempotency_key": "export:2bcfffcc-97b3-49a3-a803-a7f6cedef60d",
      "ingested_at": 1795966451,
      "sha256": "58b1961ad4c80e54fd84c725466ca86d088bfd3ab198cde9d3b67a1a310aaf42"
    }
  },
  "matching_ingestions": 1,
  "records": [
    {
      "attempts": 2,
      "delivery_id": "DLV-0001",
      "file_name": "export-2bcfffcc-97b3-49a3-a803-a7f6cedef60d.csv",
      "idempotency_key": "export:2bcfffcc-97b3-49a3-a803-a7f6cedef60d",
      "ingested_at": 1795966451,
      "sha256": "58b1961ad4c80e54fd84c725466ca86d088bfd3ab198cde9d3b67a1a310aaf42"
    }
  ]
}
```

### Backup retention

I ran `bash scripts/backup.sh` seven times into a fresh directory, then ran it once more. Before the eighth backup:

```text
mongo-20261129T153414Z-ogkIIw.archive.gz
mongo-20261129T153416Z-mZCEs0.archive.gz
mongo-20261129T153417Z-nDuAsH.archive.gz
mongo-20261129T153418Z-Nn9OCd.archive.gz
mongo-20261129T153419Z-Xbkc1u.archive.gz
mongo-20261129T153420Z-xEFNJo.archive.gz
mongo-20261129T153422Z-EKXrkc.archive.gz
```

After the eighth backup:

```text
mongo-20261129T153416Z-mZCEs0.archive.gz
mongo-20261129T153417Z-nDuAsH.archive.gz
mongo-20261129T153418Z-Nn9OCd.archive.gz
mongo-20261129T153419Z-Xbkc1u.archive.gz
mongo-20261129T153420Z-xEFNJo.archive.gz
mongo-20261129T153422Z-EKXrkc.archive.gz
mongo-20261129T153423Z-isanbl.archive.gz
```

The oldest archive was removed and the new archive was added. Seven archives remained.

## 4. AI-generated code requiring further review

- `q1_api/tests/`: Review the assumptions in the AI-assisted tests for CSV validation, review transitions, OCR retries, and delivery receipts. In particular, MongoDB mocks do not verify real transaction rollback or concurrent writes.
- `q3_deploy/scripts/smoke_test.sh` and `q3_deploy/RUNBOOK.md`: The smoke test passed from a clean checkout, and the restore drill used a separate database. Further review should focus on what the receipt assertions establish and the steps needed to switch the API to a restored database.
- `.github/workflows/ci.yml`: The workflow directory was corrected and the GitHub Actions run was verified. Review how the working directory and Compose paths are resolved for the test and build steps.

## 5. Incomplete work and next steps
