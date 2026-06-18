from __future__ import annotations

from typing import TypedDict

from app.agents.contracts import (
    CandidateSegment,
    ClipPilotJobRequest,
    FinalClipPackage,
    HighlightClip,
    PackagingSuggestion,
    ReviewChecklist,
    RoughCutPlan,
    SubtitleAsset,
    TranscriptChunk,
    TranscriptMetadata,
    UploadAsset,
    VisualCue,
)


class ClipPilotState(TypedDict, total=False):
    job_id: str
    request: ClipPilotJobRequest
    upload_assets: list[UploadAsset]
    transcript: list[TranscriptChunk]
    transcript_meta: TranscriptMetadata
    visual_cues: list[VisualCue]
    candidate_segments: list[CandidateSegment]
    ranked_clips: list[HighlightClip]
    rough_cuts: list[RoughCutPlan]
    subtitles: list[SubtitleAsset]
    packaging: list[PackagingSuggestion]
    review: ReviewChecklist
    package: FinalClipPackage
    error: str
