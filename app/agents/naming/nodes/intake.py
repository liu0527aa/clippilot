from __future__ import annotations

from pathlib import Path

from app.agents.naming.state import NamingState
from app.services.media.probe import MediaProbeService
from app.services.storage import UploadResolver


async def run(state: NamingState, *, resolver: UploadResolver, probe: MediaProbeService) -> dict:
    request = state['request']
    request.validate_input()

    if request.file_path:
        path = Path(request.file_path).resolve()
        file_id = path.stem[:8].ljust(8, '0')
    else:
        file_id = request.uploaded_file_ids[0]
        path = resolver.resolve(file_id)

    asset = probe.inspect(file_id=file_id, path=path)
    return {'upload_asset': asset}
