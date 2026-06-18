from pathlib import Path

from app.agents.contracts import TranscriptChunk
from app.services.media.subtitle_renderer import SubtitleRendererService


def test_subtitle_renderer_outputs_srt(tmp_path: Path) -> None:
    renderer = SubtitleRendererService(tmp_path)
    subtitles = renderer.render(
        job_id='job-1',
        transcript=[
            TranscriptChunk(chunk_id='chunk-1', start_seconds=0.0, end_seconds=2.0, text='你好'),
            TranscriptChunk(chunk_id='chunk-2', start_seconds=2.0, end_seconds=4.0, text='欢迎来到 ClipPilot'),
        ],
    )
    assert subtitles[0].format == 'srt'
    assert Path(subtitles[0].path).exists()
