from __future__ import annotations

from app.agents.state import ClipPilotState
from app.services.media.probe import MediaProbeService
from app.services.storage import UploadResolver


async def run(state: ClipPilotState, *, resolver: UploadResolver, probe: MediaProbeService) -> dict[str, object]:
    request = state['request']
    assets = []
    for file_id in request.uploaded_file_ids:
        path = resolver.resolve(file_id)
        assets.append(probe.inspect(file_id=file_id, path=path))
    return {'upload_assets': assets}
