from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from app.agents.contracts import CandidateSegment, UploadAsset, VisualCue
from app.core.errors import MediaToolError


class FrameSamplingService:
    """Extract real keyframe images for each candidate segment using ffmpeg."""

    def __init__(self, export_dir: Path, *, ffmpeg_bin: str = 'ffmpeg') -> None:
        self.export_dir = export_dir
        self.ffmpeg_bin = ffmpeg_bin

    def sample(self, *, job_id: str, source_asset: UploadAsset, candidate_segments: list[CandidateSegment]) -> list[VisualCue]:
        self._ensure_ffmpeg()
        cue_dir = self.export_dir / job_id / 'keyframes'
        cue_dir.mkdir(parents=True, exist_ok=True)
        cues: list[VisualCue] = []
        for index, segment in enumerate(candidate_segments, start=1):
            frame_paths = []
            timestamps = [segment.start_seconds + 0.3, min(segment.end_seconds, segment.start_seconds + 1.0)]
            for frame_index, timestamp in enumerate(timestamps, start=1):
                path = cue_dir / f"{segment.segment_id}-frame-{frame_index}.png"
                command = [
                    self.ffmpeg_bin,
                    '-y',
                    '-ss', f'{timestamp:.3f}',
                    '-i', source_asset.path,
                    '-frames:v', '1',
                    '-f', 'image2',
                    '-vcodec', 'png',
                    str(path),
                ]
                completed = subprocess.run(command, capture_output=True, text=True)
                if completed.returncode != 0:
                    raise MediaToolError(completed.stderr.strip() or f'ffmpeg frame extraction failed for {path.name}')
                frame_paths.append(str(path))
            cues.append(
                VisualCue(
                    cue_id=f'cue-{index}',
                    start_seconds=segment.start_seconds,
                    end_seconds=segment.end_seconds,
                    summary='提取了真实关键帧，可用于人工 review 和多模态判断。',
                    keyframe_paths=frame_paths,
                    motion_score=0.55 + index * 0.05,
                )
            )
        return cues

    def _ensure_ffmpeg(self) -> None:
        if shutil.which(self.ffmpeg_bin) is None:
            raise MediaToolError('ffmpeg is not installed or not available on PATH')
