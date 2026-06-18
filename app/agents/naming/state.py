from __future__ import annotations

from typing import TypedDict

from app.agents.contracts import TranscriptChunk, TranscriptMetadata, UploadAsset
from app.agents.naming.contracts import NamingRequest, NamingResult


class NamingState(TypedDict, total=False):
    job_id: str
    request: NamingRequest
    upload_asset: UploadAsset
    transcript: list[TranscriptChunk]
    transcript_meta: TranscriptMetadata
    visual_frame_paths: list[str]
    naming_result: NamingResult
