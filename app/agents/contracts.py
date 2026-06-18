from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ClipIntent(str, Enum):
    highlights = "highlights"
    short_vertical = "short_vertical"
    recap = "recap"


class TitleCandidate(BaseModel):
    title: str
    style: str
    rationale: str


class UploadAsset(BaseModel):
    file_id: str
    filename: str
    path: str
    duration_seconds: float
    fps: float
    width: int
    height: int
    has_audio: bool = True
    video_codec: str | None = None
    audio_codec: str | None = None
    rotation_degrees: int | None = 0
    display_width: int | None = None
    display_height: int | None = None
    is_vertical: bool = True


class ClipPilotJobRequest(BaseModel):
    prompt: str
    uploaded_file_ids: list[str] = Field(default_factory=list)
    target_platform: str = "douyin"
    desired_clip_count: int = 3
    desired_durations: list[int] = Field(default_factory=lambda: [15, 30])

    model_config = ConfigDict(extra="forbid")


class ClipPilotJobResponse(BaseModel):
    job_id: str
    status: str


class TranscriptChunk(BaseModel):
    chunk_id: str
    start_seconds: float
    end_seconds: float
    text: str
    speaker: str | None = None
    emphasis_score: float = 0.0
    confidence: float | None = None
    language: str | None = None


class TranscriptMetadata(BaseModel):
    provider: str
    model: str
    detected_language: str | None = None
    average_confidence: float | None = None
    has_speech: bool = True
    warnings: list[str] = Field(default_factory=list)
    preferred_content_source: str = "transcript"


class TranscriptResult(BaseModel):
    chunks: list[TranscriptChunk] = Field(default_factory=list)
    metadata: TranscriptMetadata


class VisualCue(BaseModel):
    cue_id: str
    start_seconds: float
    end_seconds: float
    summary: str
    keyframe_paths: list[str] = Field(default_factory=list)
    motion_score: float = 0.0


class CandidateSegment(BaseModel):
    segment_id: str
    start_seconds: float
    end_seconds: float
    transcript_summary: str
    transcript_chunk_ids: list[str] = Field(default_factory=list)
    visual_cue_ids: list[str] = Field(default_factory=list)
    hook_score: float = 0.0
    relevance_score: float = 0.0
    visual_summary: str | None = None
    content_source: str = "transcript"


class HighlightClip(BaseModel):
    clip_id: str
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    title: str
    rationale: str
    score: float
    style_tag: str
    transcript_excerpt: str
    evidence_excerpt: str | None = None


class RoughCutPlan(BaseModel):
    variant_name: str
    target_duration: int
    clip_ids: list[str] = Field(default_factory=list)
    timeline: list[dict[str, Any]] = Field(default_factory=list)


class SubtitleAsset(BaseModel):
    asset_id: str
    format: str
    path: str
    preview_lines: list[str] = Field(default_factory=list)


class PackagingSuggestion(BaseModel):
    title: str
    cover_copy: str
    hashtags: list[str] = Field(default_factory=list)
    publish_note: str


class ExportArtifact(BaseModel):
    name: str
    kind: str
    path: str
    download_path: str


class ReviewChecklist(BaseModel):
    grounded: bool
    pacing_score: float
    warnings: list[str] = Field(default_factory=list)


class FinalClipPackage(BaseModel):
    summary: str
    selected_clips: list[HighlightClip] = Field(default_factory=list)
    rough_cut_plans: list[RoughCutPlan] = Field(default_factory=list)
    subtitles: list[SubtitleAsset] = Field(default_factory=list)
    packaging: list[PackagingSuggestion] = Field(default_factory=list)
    artifacts: list[ExportArtifact] = Field(default_factory=list)


class ClipPilotJobResult(BaseModel):
    job_id: str
    transcript: list[TranscriptChunk]
    transcript_meta: TranscriptMetadata | None = None
    candidate_segments: list[CandidateSegment]
    ranked_clips: list[HighlightClip]
    package: FinalClipPackage
    review: ReviewChecklist
