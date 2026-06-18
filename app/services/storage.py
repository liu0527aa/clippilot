from __future__ import annotations

import re
from pathlib import Path

from app.core.errors import UploadNotFoundError

FILE_ID_PATTERN = re.compile(r'^[0-9a-f]{8}$')


class UploadResolver:
    def __init__(self, upload_dir: Path) -> None:
        self.upload_dir = upload_dir

    def resolve(self, file_id: str) -> Path:
        if not FILE_ID_PATTERN.fullmatch(file_id):
            raise UploadNotFoundError(f"Upload id format is invalid: {file_id}")
        matches = list(self.upload_dir.glob(f"{file_id}__*"))
        if not matches:
            raise UploadNotFoundError(f"Upload {file_id} does not exist")
        return matches[0].resolve()
