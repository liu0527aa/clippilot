from __future__ import annotations

from app.agents.state import ClipPilotState
from app.infrastructure.llm.llm_client import LLMAssistant


async def run(state: ClipPilotState, *, llm: LLMAssistant) -> dict[str, object]:
    package = state['package']
    review = await llm.review_package(
        highlights=state.get('ranked_clips', []),
        artifact_names=[artifact.name for artifact in package.artifacts],
    )
    return {'review': review}
