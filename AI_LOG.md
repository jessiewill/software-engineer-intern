# AI interaction record


## Interaction 1: API tests

| Field | Description |
|---|---|
| Tool or model | OpenAI Codex |
| Prompt or record | Help write pytest cases for the core API, OCR, and export delivery. |
| Affected files | `q1_api/tests/` |

### Adopted output

Used test examples for CSV validation, review transitions, OCR retries, and delivery receipt checks.

### Changes and rejected output

I ran the tests. Tests that mock MongoDB do not verify real transaction rollback or concurrent writes.

## Interaction 2: Deployment verification

| Field | Description |
|---|---|
| Tool or model | OpenAI Codex |
| Prompt or record | Help write a smoke test and verify deployment, backup retention, and restore. |
| Affected files | `q3_deploy/scripts/smoke_test.sh`, `q3_deploy/RUNBOOK.md` |

### Adopted output

Used checks for readiness, upload, OCR, both review stages, export, and receipt persistence. Used command examples to verify retention of seven backups and restore an archive into a separate database.

### Changes and rejected output

I ran the smoke test from a clean checkout and performed the isolated restore drill.

## Interaction 3: CI verification

| Field | Description |
|---|---|
| Tool or model | OpenAI Codex |
| Prompt or record | Help run pytest and the Compose image build on each push. |
| Affected files | `.github/workflows/ci.yml` |

### Adopted output

Used a push-triggered GitHub Actions workflow for pytest and `docker compose build`.

### Changes and rejected output

I corrected the workflow directory and verified the GitHub Actions run.
