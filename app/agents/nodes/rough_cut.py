from __future__ import annotations

from app.agents.state import ClipPilotState
from app.services.media.clipper import RoughCutClipperService


async def run(state: ClipPilotState, *, clipper: RoughCutClipperService) -> dict[str, object]:
    assets = state.get('upload_assets', [])
    if not assets:
        return {'rough_cuts': [], 'artifacts': []}
    plans, artifacts = clipper.build_clips(
        job_id=state['job_id'],
        source_asset=assets[0],
        highlights=state.get('ranked_clips', []),
        desired_durations=state['request'].desired_durations,
    )
    return {'rough_cuts': plans, 'artifacts': artifacts}
