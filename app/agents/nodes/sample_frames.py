from __future__ import annotations

from app.agents.state import ClipPilotState
from app.infrastructure.llm.llm_client import LLMAssistant
from app.services.vision.frame_filter import FrameSamplingService


async def run(state: ClipPilotState, *, sampler: FrameSamplingService, llm: LLMAssistant) -> dict[str, object]:
    segments = state.get('candidate_segments', [])
    assets = state.get('upload_assets', [])
    if not assets:
        return {'visual_cues': [], 'candidate_segments': segments}
    cues = sampler.sample(job_id=state['job_id'], source_asset=assets[0], candidate_segments=segments)
    enriched_segments = []
    use_visual = bool(state.get('transcript_meta') and state['transcript_meta'].preferred_content_source == 'visual')
    visual_descriptions = await llm.describe_visual_segments(prompt=state['request'].prompt, cues=cues) if cues else []
    for index, (segment, cue) in enumerate(zip(segments, cues, strict=False)):
        visual_summary = visual_descriptions[index] if index < len(visual_descriptions) else cue.summary
        cues[index] = cue.model_copy(update={'summary': visual_summary})
        updated_segment = segment.model_copy(update={
            'visual_cue_ids': [cue.cue_id],
            'visual_summary': visual_summary,
            'content_source': 'visual' if use_visual else segment.content_source,
        })
        enriched_segments.append(updated_segment)
    return {'visual_cues': cues, 'candidate_segments': enriched_segments}
