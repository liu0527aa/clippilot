from __future__ import annotations

from app.agents.contracts import CandidateSegment, HighlightClip, TranscriptChunk, TranscriptMetadata, VisualCue
from app.infrastructure.llm.llm_client import LLMAssistant


class HighlightRankingService:
    def __init__(self, llm: LLMAssistant) -> None:
        self.llm = llm

    async def rank(
        self,
        *,
        prompt: str,
        transcript: list[TranscriptChunk],
        candidate_segments: list[CandidateSegment],
        visual_cues: list[VisualCue],
        transcript_meta: TranscriptMetadata | None = None,
    ) -> list[HighlightClip]:
        cue_by_id = {cue.cue_id: cue for cue in visual_cues}
        transcript_by_id = {chunk.chunk_id: chunk for chunk in transcript}
        payload = []
        use_visual = bool(transcript_meta and transcript_meta.preferred_content_source == 'visual')
        for segment in candidate_segments:
            transcript_excerpt = ' '.join(
                transcript_by_id[chunk_id].text
                for chunk_id in segment.transcript_chunk_ids
                if chunk_id in transcript_by_id
            )
            visual_summary = ' '.join(cue_by_id[cue_id].summary for cue_id in segment.visual_cue_ids if cue_id in cue_by_id).strip()
            preferred_summary = segment.visual_summary or visual_summary if use_visual or segment.content_source == 'visual' else transcript_excerpt or segment.transcript_summary
            payload.append(
                {
                    'segment_id': segment.segment_id,
                    'start_seconds': segment.start_seconds,
                    'end_seconds': segment.end_seconds,
                    'transcript_summary': transcript_excerpt or segment.transcript_summary,
                    'visual_summary': visual_summary,
                    'preferred_summary': preferred_summary,
                    'hook_score': segment.hook_score,
                    'content_source': segment.content_source,
                }
            )
        return await self.llm.rank_highlights(prompt=prompt, candidates=payload)
