import csv
import io
from unittest.mock import MagicMock, Mock

import pytest

from app.services import export_service


def test_csv_preserves_original_fields_and_escaping():
    case = {
        "case_ref": "TEST-001",
        "applicant_name": 'Test, "Applicant"',
        "id_number": "TEST-ID-001",
        "dob": "1990-01-01",
        "issue_date": "2020-01-01",
        "image_ref": "scan.jpg",
        "ocr_fields": {"full_name": "Different OCR Name"},
    }

    content = export_service.build_csv([case])
    reader = csv.DictReader(io.StringIO(content))

    assert reader.fieldnames == export_service.CSV_FIELDS
    assert list(reader) == [{
        field: case[field]
        for field in export_service.CSV_FIELDS
    }]


def test_no_approved_cases_does_not_create_export(monkeypatch):
    repository = Mock()
    repository.find_approved_cases.return_value = []

    session = MagicMock()
    session.__enter__.return_value = session
    session.with_transaction.side_effect = (
        lambda callback: callback(session)
    )
    mongo = Mock()
    mongo.start_session.return_value = session

    monkeypatch.setattr(
        export_service,
        "find_batch_by_id",
        Mock(return_value={"_id": "batch-1"}),
    )
    monkeypatch.setattr(
        export_service, "mongo_client", mongo
    )
    monkeypatch.setattr(
        export_service, "export_repository", repository
    )

    with pytest.raises(export_service.NoApprovedCasesError):
        export_service.create_export("batch-1")

    repository.insert_export.assert_not_called()
    repository.mark_cases_exported.assert_not_called()