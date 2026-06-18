from __future__ import annotations

from app.agents.naming.state import NamingState
from app.services.speech.asr import ASRService


async def run(state: NamingState, *, asr: ASRService) -> dict:
    asset = state.get('upload_asset')
    if not asset:
        return {'transcript': [], 'transcript_meta': None}
    result = asr.transcribe(asset)
    return {'transcript': result.chunks, 'transcript_meta': result.metadata}
