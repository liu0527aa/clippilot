from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from app.agents.contracts import UploadAsset
from app.core.errors import MediaToolError


class MediaProbeService:
    """Inspect uploaded videos with ffprobe and return render-ready source metadata."""

    def __init__(self, *, ffprobe_bin: str = 'ffprobe') -> None:
        self.ffprobe_bin = ffprobe_bin

    def inspect(self, *, file_id: str, path: Path) -> UploadAsset:
        self._ensure_ffprobe()
        probe_data = self._probe(path)
        format_info = probe_data.get('format', {})
        streams = probe_data.get('streams', [])
        video_stream = next((stream for stream in streams if stream.get('codec_type') == 'video'), None)
        if video_stream is None:
            raise MediaToolError(f'No video stream found in {path.name}')
        audio_stream = next((stream for stream in streams if stream.get('codec_type') == 'audio'), None)

        width = int(video_stream.get('width') or 0)
        height = int(video_stream.get('height') or 0)
        if width <= 0 or height <= 0:
            raise MediaToolError(f'Invalid video dimensions for {path.name}')

        avg_frame_rate = str(video_stream.get('avg_frame_rate') or '0/1')
        fps = self._parse_ratio(avg_frame_rate)
        duration_seconds = float(format_info.get('duration') or video_stream.get('duration') or 0.0)
        if duration_seconds <= 0:
            raise MediaToolError(f'Unable to determine duration for {path.name}')

        rotation = self._extract_rotation(video_stream)
        if rotation in {90, 270, -90, -270}:
            display_width, display_height = height, width
        else:
            display_width, display_height = width, height
        is_vertical = display_height >= display_width

        return UploadAsset(
            file_id=file_id,
            filename=path.name,
            path=str(path),
            duration_seconds=duration_seconds,
            fps=fps or 30.0,
            width=width,
            height=height,
            has_audio=audio_stream is not None,
            video_codec=video_stream.get('codec_name'),
            audio_codec=audio_stream.get('codec_name') if audio_stream else None,
            rotation_degrees=rotation,
            display_width=display_width,
            display_height=display_height,
            is_vertical=is_vertical,
        )

    def _ensure_ffprobe(self) -> None:
        if shutil.which(self.ffprobe_bin) is None:
            raise MediaToolError('ffprobe is not installed or not available on PATH')

    def _probe(self, path: Path) -> dict:
        command = [
            self.ffprobe_bin,
            '-v', 'error',
            '-show_streams',
            '-show_format',
            '-of', 'json',
            str(path),
        ]
        completed = subprocess.run(command, capture_output=True, text=True)
        if completed.returncode != 0:
            raise MediaToolError(f'ffprobe failed for {path.name}: {completed.stderr.strip() or completed.stdout.strip()}')
        try:
            return json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise MediaToolError(f'ffprobe returned invalid JSON for {path.name}') from exc

    @staticmethod
    def _parse_ratio(value: str) -> float:
        if not value or value == '0/0':
            return 0.0
        numerator, denominator = value.split('/', 1)
        denominator_value = float(denominator)
        if denominator_value == 0:
            return 0.0
        return float(numerator) / denominator_value

    @staticmethod
    def _extract_rotation(video_stream: dict) -> int:
        tags = video_stream.get('tags', {})
        rotate = tags.get('rotate') if isinstance(tags, dict) else None
        if rotate is not None:
            try:
                return int(rotate)
            except ValueError:
                return 0
        side_data = video_stream.get('side_data_list') or []
        for item in side_data:
            rotation = item.get('rotation')
            if rotation is not None:
                try:
                    return int(rotation)
                except ValueError:
                    return 0
        return 0
