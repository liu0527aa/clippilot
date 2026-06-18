from __future__ import annotations

from app.agents.naming.contracts import NamingResult
from app.agents.naming.state import NamingState
from app.infrastructure.llm.llm_client import LLMAssistant


async def run(state: NamingState, *, llm: LLMAssistant) -> dict:
    request = state['request']
    transcript = state.get('transcript', [])
    transcript_meta = state.get('transcript_meta')
    frame_paths = state.get('visual_frame_paths', [])

    transcript_text = ' '.join(c.text for c in transcript).strip()

    has_speech = bool(transcript_text) and (transcript_meta is None or transcript_meta.has_speech)
    has_visual = bool(frame_paths)

    if has_speech and has_visual:
        content_source = 'both'
    elif has_speech:
        content_source = 'transcript'
    else:
        content_source = 'visual'

    titles = await llm.suggest_titles(
        prompt=request.prompt,
        transcript_text=transcript_text,
        frame_paths=frame_paths,
        count=request.count,
    )

    return {'naming_result': NamingResult(titles=titles, content_source=content_source)}
