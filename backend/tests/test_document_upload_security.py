"""Document uploads must be validated before saving or processing."""
import pytest
from tests.conftest import headers
from app.api.v1.endpoints import documents


@pytest.fixture
def offline_processing(monkeypatch):
    saved = []

    def save(content, filename):
        saved.append((content, filename))
        return filename

    async def process(path, mime):
        return {"success": True, "document_type": "receipt", "extracted_text": ""}

    monkeypatch.setattr(documents.document_service, "save_uploaded_file", save)
    monkeypatch.setattr(documents.document_service, "process_document", process)
    return saved


@pytest.mark.parametrize("name,content,mime", [
    ("bad.pdf", b"not a PDF", "application/pdf"),
    ("pdf", b"%PDF-1.7", "application/pdf"),
    ("bad.exe", b"%PDF-1.7", "application/pdf"),
    ("bad.png", b"%PDF-1.7", "image/png"),
    ("bad.pdf", b"%PDF-1.7", "image/jpeg"),
])
def test_reject_mismatched_upload(client, two_tenants, offline_processing, name, content, mime):
    user, _ = two_tenants
    result = client.post("/api/v1/documents/upload", files={"file": (name, content, mime)},
                         params={"save_to_db": False}, headers=headers(user))
    assert result.status_code == 400
    assert not offline_processing


def test_bounded_read_and_bulk(client, two_tenants, offline_processing, monkeypatch):
    monkeypatch.setattr(documents, "MAX_DOCUMENT_BYTES", 12)
    user, _ = two_tenants
    files = {"file": ("too-large.pdf", b"%PDF-1.7" + b"x" * 16, "application/pdf")}
    result = client.post("/api/v1/documents/upload", files=files, headers=headers(user))
    assert result.status_code == 413
    assert not offline_processing
    result = client.post("/api/v1/documents/upload/bulk", files=[
        ("files", ("too-large.pdf", b"%PDF-1.7" + b"x" * 16, "application/pdf")),
        ("files", ("good.PDF", b"%PDF-1.7", "application/pdf")),
    ], headers=headers(user))
    assert result.status_code == 200
    assert result.json()["processed"] == 1
    assert result.json()["failed"] == 1
    assert len(offline_processing) == 1
    assert offline_processing[0][1].endswith(".pdf")


@pytest.mark.parametrize("name,content,mime", [
    ("good.jpg", b"\xff\xd8\xff", "image/jpeg"),
    ("good.png", b"\x89PNG\r\n\x1a\n", "image/png"),
    ("good.tif", b"MM\x00*", "image/tiff"),
])
def test_supported_types(client, two_tenants, offline_processing, name, content, mime):
    user, _ = two_tenants
    result = client.post("/api/v1/documents/upload", files={"file": (name, content, mime)},
                         params={"save_to_db": False}, headers=headers(user))
    assert result.status_code == 200
    assert len(offline_processing) == 1


def test_bulk_file_count(client, two_tenants, offline_processing, monkeypatch):
    monkeypatch.setattr(documents, "MAX_BULK_FILES", 1)
    user, _ = two_tenants
    result = client.post("/api/v1/documents/upload/bulk", files=[
        ("files", ("one.pdf", b"%PDF-1.7", "application/pdf")),
        ("files", ("two.pdf", b"%PDF-1.7", "application/pdf")),
    ], headers=headers(user))
    assert result.status_code == 413
    assert not offline_processing
