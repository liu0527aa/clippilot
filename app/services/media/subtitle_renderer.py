from __future__ import annotations

from pathlib import Path

from app.agents.contracts import SubtitleAsset, TranscriptChunk


class SubtitleRendererService:
    def __init__(self, export_dir: Path) -> None:
        self.export_dir = export_dir

    def render(self, *, job_id: str, transcript: list[TranscriptChunk]) -> list[SubtitleAsset]:
        run_dir = self.export_dir / job_id
        run_dir.mkdir(parents=True, exist_ok=True)
        subtitle_path = run_dir / 'captions.srt'
        lines = []
        for index, chunk in enumerate(transcript, start=1):
            lines.extend(
                [
                    str(index),
                    f"{_format_srt_time(chunk.start_seconds)} --> {_format_srt_time(chunk.end_seconds)}",
                    chunk.text,
                    '',
                ]
            )
        subtitle_path.write_text('\n'.join(lines), encoding='utf-8')
        return [
            SubtitleAsset(
                asset_id='subtitle-1',
                format='srt',
                path=str(subtitle_path),
                preview_lines=[chunk.text for chunk in transcript[:3]],
            )
        ]


def _format_srt_time(seconds: float) -> str:
    total_millis = int(seconds * 1000)
    hours, remainder = divmod(total_millis, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"
