from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from app.agents.contracts import ExportArtifact, HighlightClip, RoughCutPlan, UploadAsset
from app.core.errors import MediaToolError


class RoughCutClipperService:
    """Render real vertical MP4 rough cuts from selected highlight segments."""

    def __init__(self, export_dir: Path, *, ffmpeg_bin: str = 'ffmpeg') -> None:
        self.export_dir = export_dir
        self.ffmpeg_bin = ffmpeg_bin

    def build_clips(
        self,
        *,
        job_id: str,
        source_asset: UploadAsset,
        highlights: list[HighlightClip],
        desired_durations: list[int],
    ) -> tuple[list[RoughCutPlan], list[ExportArtifact]]:
        self._ensure_ffmpeg()
        run_dir = self.export_dir / job_id
        run_dir.mkdir(parents=True, exist_ok=True)
        plans: list[RoughCutPlan] = []
        artifacts: list[ExportArtifact] = []

        for duration in desired_durations:
            selected = self._select_highlights(highlights, target_duration=duration)
            timeline = [
                {
                    'clip_id': item.clip_id,
                    'source_file_id': source_asset.file_id,
                    'source_path': source_asset.path,
                    'start_seconds': item.start_seconds,
                    'end_seconds': item.end_seconds,
                    'duration_seconds': item.duration_seconds,
                    'title': item.title,
                    'transform': 'vertical_fit_pad',
                    'has_audio': source_asset.has_audio,
                }
                for item in selected
            ]
            plan = RoughCutPlan(
                variant_name=f'vertical-{duration}s',
                target_duration=duration,
                clip_ids=[item.clip_id for item in selected],
                timeline=timeline,
            )
            plans.append(plan)

            timeline_path = run_dir / f'timeline-{duration}s.json'
            timeline_path.write_text(json.dumps(plan.model_dump(mode='json'), ensure_ascii=False, indent=2), encoding='utf-8')

            clip_path = run_dir / f'rough-cut-{duration}s.mp4'
            self._render(source_path=Path(source_asset.path), output_path=clip_path, timeline=timeline, has_audio=source_asset.has_audio)
            artifacts.extend(
                [
                    ExportArtifact(
                        name=timeline_path.name,
                        kind='timeline_json',
                        path=str(timeline_path),
                        download_path=f'/api/exports/{job_id}/download/{timeline_path.name}',
                    ),
                    ExportArtifact(
                        name=clip_path.name,
                        kind='rough_cut_video',
                        path=str(clip_path),
                        download_path=f'/api/exports/{job_id}/download/{clip_path.name}',
                    ),
                ]
            )
        return plans, artifacts

    def _render(self, *, source_path: Path, output_path: Path, timeline: list[dict], has_audio: bool) -> None:
        if not timeline:
            raise MediaToolError('Cannot render rough cut without timeline segments')

        filters = []
        concat_inputs = []
        concat_video_inputs = []
        for index, segment in enumerate(timeline):
            start = float(segment['start_seconds'])
            end = float(segment['end_seconds'])
            filters.append(
                f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS,scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1[v{index}]"
            )
            concat_video_inputs.append(f'[v{index}]')
            if has_audio:
                filters.append(f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS[a{index}]")
                concat_inputs.extend([f'[v{index}]', f'[a{index}]'])

        if has_audio:
            filters.append(f"{''.join(concat_inputs)}concat=n={len(timeline)}:v=1:a=1[outv][outa]")
        else:
            filters.append(f"{''.join(concat_video_inputs)}concat=n={len(timeline)}:v=1:a=0[outv]")

        command = [self.ffmpeg_bin, '-y', '-i', str(source_path)]
        if not has_audio:
            command.extend(['-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=44100'])
        command.extend(['-filter_complex', ';'.join(filters), '-map', '[outv]'])
        if has_audio:
            command.extend(['-map', '[outa]'])
        else:
            command.extend(['-map', '1:a:0', '-shortest'])
        command.extend([
            '-c:v', 'libx264',
            '-preset', 'veryfast',
            '-pix_fmt', 'yuv420p',
            '-c:a', 'aac',
            '-movflags', '+faststart',
            str(output_path),
        ])
        completed = subprocess.run(command, capture_output=True, text=True)
        if completed.returncode != 0:
            raise MediaToolError(completed.stderr.strip() or f'ffmpeg render failed for {output_path.name}')

    def _ensure_ffmpeg(self) -> None:
        if shutil.which(self.ffmpeg_bin) is None:
            raise MediaToolError('ffmpeg is not installed or not available on PATH')

    @staticmethod
    def _select_highlights(highlights: list[HighlightClip], *, target_duration: int) -> list[HighlightClip]:
        if not highlights:
            raise MediaToolError('No ranked highlights available for rough-cut rendering')
        selected = []
        total = 0.0
        for item in highlights:
            if total >= target_duration:
                break
            selected.append(item)
            total += item.duration_seconds
        return selected or highlights[:1]
