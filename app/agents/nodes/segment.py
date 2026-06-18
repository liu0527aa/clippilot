from __future__ import annotations

from app.agents.contracts import CandidateSegment, TranscriptChunk
from app.agents.state import ClipPilotState


async def run(state: ClipPilotState) -> dict[str, object]:
    transcript = state.get('transcript', [])
    transcript_meta = state.get('transcript_meta')
    if not transcript or (transcript_meta and transcript_meta.preferred_content_source == 'visual'):
        return {'candidate_segments': _build_visual_segments(state)}
    return {'candidate_segments': _merge_transcript_chunks(transcript)}


def _merge_transcript_chunks(transcript: list[TranscriptChunk]) -> list[CandidateSegment]:
    groups: list[list[TranscriptChunk]] = []
    current: list[TranscriptChunk] = []
    for chunk in transcript:
        if not current:
            current = [chunk]
            continue
        gap = chunk.start_seconds - current[-1].end_seconds
        projected_duration = chunk.end_seconds - current[0].start_seconds
        current_text = ' '.join(item.text for item in current)
        should_split = gap > 1.6 or projected_duration > 14 or (len(current_text) > 70 and current[-1].text.endswith(('。', '！', '？', '.', '!', '?')))
        if should_split:
            groups.append(current)
            current = [chunk]
        else:
            current.append(chunk)
    if current:
        groups.append(current)

    segments = []
    for index, group in enumerate(groups, start=1):
        merged_text = ' '.join(item.text.strip() for item in group if item.text.strip())
        max_emphasis = max(item.emphasis_score for item in group)
        avg_emphasis = sum(item.emphasis_score for item in group) / len(group)
        start = group[0].start_seconds
        segments.append(
            CandidateSegment(
                segment_id=f'segment-{index}',
                start_seconds=start,
                end_seconds=group[-1].end_seconds,
                transcript_summary=merged_text,
                transcript_chunk_ids=[item.chunk_id for item in group],
                visual_cue_ids=[],
                hook_score=min(max_emphasis + (0.06 if start < 6 else 0), 0.99),
                relevance_score=min(avg_emphasis + 0.12, 0.95),
                visual_summary=None,
                content_source='transcript',
            )
        )
    return segments


def _build_visual_segments(state: ClipPilotState) -> list[CandidateSegment]:
    assets = state.get('upload_assets', [])
    if not assets:
        return []
    asset = assets[0]
    count = max(state['request'].desired_clip_count, 3)
    window_length = min(8.0, max(4.0, asset.duration_seconds / max(count, 1) / 1.5))
    if count == 1:
        starts = [0.0]
    else:
        step = max((asset.duration_seconds - window_length) / max(count - 1, 1), 0.0)
        starts = [round(index * step, 3) for index in range(count)]
    segments = []
    for index, start in enumerate(starts, start=1):
        end = min(asset.duration_seconds, start + window_length)
        segments.append(
            CandidateSegment(
                segment_id=f'segment-{index}',
                start_seconds=start,
                end_seconds=end,
                transcript_summary=f'视觉候选片段 {index}',
                transcript_chunk_ids=[],
                visual_cue_ids=[],
                hook_score=0.68 + index * 0.04,
                relevance_score=0.66 + index * 0.03,
                visual_summary='等待基于关键帧生成视觉摘要',
                content_source='visual',
            )
        )
    return segments
