from __future__ import annotations

import subprocess
from pathlib import Path

from app.agents.naming.state import NamingState

FRAME_COUNT = 4


async def run(state: NamingState, *, export_dir: Path) -> dict:
    asset = state.get('upload_asset')
    if not asset or asset.duration_seconds <= 0:
        return {'visual_frame_paths': []}

    out_dir = export_dir / f"naming_{asset.file_id}"
    out_dir.mkdir(parents=True, exist_ok=True)

    duration = asset.duration_seconds
    timestamps = [duration * (i + 1) / (FRAME_COUNT + 1) for i in range(FRAME_COUNT)]

    frame_paths: list[str] = []
    for i, ts in enumerate(timestamps):
        path = out_dir / f"frame_{i:02d}.jpg"
        cmd = [
            'ffmpeg', '-y',
            '-ss', f'{ts:.3f}',
            '-i', asset.path,
            '-frames:v', '1',
            '-f', 'image2',
            str(path),
        ]
        result = subprocess.run(cmd, capture_output=True)
        if result.returncode == 0 and path.exists():
            frame_paths.append(str(path))

    return {'visual_frame_paths': frame_paths}
