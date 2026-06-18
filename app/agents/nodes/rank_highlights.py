from __future__ import annotations

from app.agents.state import ClipPilotState
from app.services.ranking.highlight_ranker import HighlightRankingService


async def run(state: ClipPilotState, *, ranker: HighlightRankingService) -> dict[str, object]:
    request = state['request']
    ranked = await ranker.rank(
        prompt=request.prompt,
        transcript=state.get('transcript', []),
        candidate_segments=state.get('candidate_segments', []),
        visual_cues=state.get('visual_cues', []),
        transcript_meta=state.get('transcript_meta'),
    )
    return {'ranked_clips': ranked}
