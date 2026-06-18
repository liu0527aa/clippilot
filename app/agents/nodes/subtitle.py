from __future__ import annotations

from app.agents.state import ClipPilotState
from app.services.media.subtitle_renderer import SubtitleRendererService


async def run(state: ClipPilotState, *, renderer: SubtitleRendererService) -> dict[str, object]:
    subtitles = renderer.render(job_id=state['job_id'], transcript=state.get('transcript', []))
    return {'subtitles': subtitles}
