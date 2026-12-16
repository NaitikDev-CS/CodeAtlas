from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from fastapi import HTTPException, UploadFile

from backend.app.config import settings

DEFAULT_EXCLUDES = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}


def _safe_destination(root: Path, member_name: str) -> Path:
    target = (root / member_name).resolve()
    if root.resolve() not in target.parents and target != root.resolve():
        raise HTTPException(status_code=400, detail="ZIP contains an unsafe path")
    return target


async def ingest_zip(upload: UploadFile, project_id: int) -> Path:
    if upload.content_type not in {"application/zip", "application/x-zip-compressed"}:
        raise HTTPException(status_code=400, detail="Upload must be a ZIP archive")

    destination = settings.data_dir / "projects" / str(project_id)
    destination.mkdir(parents=True, exist_ok=True)
    archive_path = settings.data_dir / "uploads" / f"{project_id}.zip"
    archive_path.parent.mkdir(parents=True, exist_ok=True)

    written = 0
    try:
        with archive_path.open("wb") as output:
            while chunk := await upload.read(1024 * 1024):
                written += len(chunk)
                if written > settings.upload_limit_bytes:
                    raise HTTPException(status_code=413, detail="Archive exceeds upload limit")
                output.write(chunk)

        with zipfile.ZipFile(archive_path) as archive:
            for info in archive.infolist():
                target = _safe_destination(destination, info.filename)
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                if any(part in DEFAULT_EXCLUDES for part in Path(info.filename).parts):
                    continue
                if info.file_size > settings.upload_limit_bytes:
                    raise HTTPException(status_code=413, detail="A file exceeds upload limit")
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output, length=1024 * 1024)
    except (OSError, zipfile.BadZipFile) as exc:
        shutil.rmtree(destination, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"Unable to read ZIP archive: {exc}") from exc
    finally:
        archive_path.unlink(missing_ok=True)

    return destination

