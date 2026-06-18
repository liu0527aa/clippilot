from __future__ import annotations

from app.agents.state import ClipPilotState
from app.services.speech.asr import ASRService


async def run(state: ClipPilotState, *, asr: ASRService) -> dict[str, object]:
    assets = state.get('upload_assets', [])
    if not assets:
        return {'transcript': [], 'transcript_meta': None}
    result = asr.transcribe(assets[0])
    return {'transcript': result.chunks, 'transcript_meta': result.metadata}
