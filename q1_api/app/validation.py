"""CSV decoding and row validation, independent of HTTP and database access."""
import csv
import io
from datetime import date


def is_valid_date(value: str) -> bool:
    try:
        parsed_date = date.fromisoformat(value)
    except ValueError:
        return False

    return parsed_date.isoformat() == value


def parse_csv(content: bytes) -> list[dict]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("CSV must use UTF-8 encoding")
    reader = csv.DictReader(io.StringIO(text), strict=True)
    required_fields = {
        "case_ref",
        "applicant_name",
        "id_number",
        "dob",
        "issue_date",
        "image_ref",
    }
    try:
        missing_columns = required_fields - set(reader.fieldnames or [])
        if missing_columns:
            raise ValueError(
                "missing CSV columns: "
                + ", ".join(sorted(missing_columns))
            )

        rows = list(reader)
    except csv.Error as error:
        raise ValueError(f"invalid CSV: {error}") from error

    return rows


def validate_rows(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    accepted_rows = []
    rejected_rows = []
    seen_case_refs = {}

    for row_number, row in enumerate(rows, start=2):
        case_ref = (row.get("case_ref") or "").strip()

        if not case_ref:
            rejected_rows.append({
                "row": row_number,
                "case_ref": case_ref,
                "reason": "case_ref is required",
            })
            continue

        if case_ref in seen_case_refs:
            rejected_rows.append({
                "row": row_number,
                "case_ref": case_ref,
                "reason": (
                    f"duplicate case_ref, first seen at row "
                    f"{seen_case_refs[case_ref]}"
                ),
            })
            continue

        seen_case_refs[case_ref] = row_number
        row["case_ref"] = case_ref

        applicant_name = (row.get("applicant_name") or "").strip()
        if not applicant_name:
            rejected_rows.append({
                "row": row_number,
                "case_ref": row.get("case_ref"),
                "reason": "applicant_name is required",
            })
            continue
        row["applicant_name"] = applicant_name

        missing_fields = []
        for field in ("id_number", "image_ref"):
            value = (row.get(field) or "").strip()
            if not value:
                missing_fields.append(field)
            row[field] = value
        if missing_fields:
            rejected_rows.append({
                "row": row_number,
                "case_ref": case_ref,
                "reason": (
                    "required fields missing: "
                    + ", ".join(missing_fields)
                ),
            })
            continue

        invalid_date_fields = []
        for field in ("dob", "issue_date"):
            value = row.get(field) or ""
            if not is_valid_date(value):
                invalid_date_fields.append(field)
        if invalid_date_fields:
            rejected_rows.append({
                "row": row_number,
                "case_ref": row.get("case_ref"),
                "reason": (
                    "invalid date, expected YYYY-MM-DD: "
                    + ", ".join(invalid_date_fields)
                ),
            })
            continue

        accepted_rows.append(row)
    return accepted_rows, rejected_rows
