from __future__ import annotations

from app.agents.state import ClipPilotState
from app.infrastructure.llm.llm_client import LLMAssistant
from app.services.media.export_packager import ExportPackagerService


async def run(
    state: ClipPilotState,
    *,
    llm: LLMAssistant,
    packager: ExportPackagerService,
) -> dict[str, object]:
    highlights = state.get('ranked_clips', [])
    user_prompt = state['request'].prompt
    packaging = await llm.generate_packaging(highlights=highlights, prompt=user_prompt)
    transcript_meta = state.get('transcript_meta')
    source_name = state.get('upload_assets', [None])[0].filename if state.get('upload_assets') else '上传视频'
    if transcript_meta and transcript_meta.preferred_content_source == 'visual':
        summary = f"ClipPilot 基于《{source_name}》的画面内容生成了 {len(highlights)} 个高光切片候选。"
    else:
        summary = f"ClipPilot 基于《{source_name}》的真实语音内容生成了 {len(highlights)} 个高光切片候选。"
    package = packager.package(
        job_id=state['job_id'],
        summary=summary,
        selected_clips=highlights,
        rough_cut_plans=state.get('rough_cuts', []),
        subtitles=state.get('subtitles', []),
        packaging=packaging,
        prior_artifacts=state.get('artifacts', []),
    )
    return {'packaging': packaging, 'package': package}
