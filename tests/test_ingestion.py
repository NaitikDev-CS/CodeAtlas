import asyncio
import io
import zipfile

import pytest
from fastapi import HTTPException

from backend.app.services.ingestion import ingest_zip


class Upload:
    content_type = "application/zip"

    def __init__(self, data: bytes) -> None:
        self.data = data

    async def read(self, size: int) -> bytes:
        chunk, self.data = self.data[:size], self.data[size:]
        return chunk


def test_zip_ingestion_ignores_excludes(monkeypatch, tmp_path) -> None:
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr("src/main.py", "print('ok')\n")
        output.writestr("src/__pycache__/main.pyc", "binary")
    monkeypatch.setattr("backend.app.services.ingestion.settings.data_dir", tmp_path)

    root = asyncio.run(ingest_zip(Upload(archive.getvalue()), 42))

    assert (root / "src" / "main.py").exists()
    assert not (root / "src" / "__pycache__").exists()


def test_zip_ingestion_rejects_traversal(monkeypatch, tmp_path) -> None:
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr("../outside.py", "print('bad')\n")
    monkeypatch.setattr("backend.app.services.ingestion.settings.data_dir", tmp_path)

    with pytest.raises(HTTPException) as error:
        asyncio.run(ingest_zip(Upload(archive.getvalue()), 43))

    assert error.value.status_code == 400
