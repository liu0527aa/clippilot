from pathlib import Path

import pytest

from app.agents.contracts import ClipPilotJobRequest
from app.agents.graph import ClipPilotWorkflow, WorkflowContext
from app.core.config import get_settings
from app.infrastructure.events.event_sink import InMemoryJobEventSink
from app.infrastructure.llm.anthropic_client import AnthropicClipAssistant
from app.infrastructure.llm.prompt_loader import PromptLoader
from app.services.media.clipper import RoughCutClipperService
from app.services.media.export_packager import ExportPackagerService
from app.services.media.probe import MediaProbeService
from app.services.media.subtitle_renderer import SubtitleRendererService
from app.services.ranking.highlight_ranker import HighlightRankingService
from app.services.speech.asr import MockASRService
from app.services.storage import UploadResolver
from app.services.vision.frame_filter import FrameSamplingService


@pytest.mark.asyncio
async def test_clippilot_workflow_generates_export_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('UPLOAD_DIR', str(tmp_path / 'app' / 'uploads'))
    monkeypatch.setenv('EXPORT_DIR', str(tmp_path / 'app' / 'exports'))
    monkeypatch.setenv('FIXTURE_DIR', str(tmp_path / 'app' / 'data' / 'fixtures'))
    monkeypatch.setenv('DEMO_VIDEO_DIR', str(tmp_path / 'app' / 'data' / 'demo_videos'))
    monkeypatch.setenv('PROMPT_ASSET_DIR', str(tmp_path / 'app' / 'data' / 'prompt_assets'))
    get_settings.cache_clear()
    settings = get_settings()
    settings.fixture_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    fixture = settings.fixture_dir / 'demo_product_pitch.transcript.json'
    fixture.write_text(
        '{"chunks": ['
        '{"chunk_id": "chunk-1", "start_seconds": 0.0, "end_seconds": 4.0, "text": "开头卖点很强", "speaker": "host", "emphasis_score": 0.9},'
        '{"chunk_id": "chunk-2", "start_seconds": 4.0, "end_seconds": 8.0, "text": "第二段解释卖点", "speaker": "host", "emphasis_score": 0.88}'
        ']}'
        ,
        encoding='utf-8',
    )

    video_path = settings.upload_dir / 'beefcafe__demo_product_pitch.mp4'
    command = [
        'ffmpeg',
        '-y',
        '-f', 'lavfi',
        '-i', 'color=c=0x2b2d42:s=720x1280:d=8:r=30',
        '-f', 'lavfi',
        '-i', 'sine=frequency=660:sample_rate=44100:d=8',
        '-vf', 'drawbox=x=80:y=140:w=560:h=1000:color=0x3a86ff@0.25:t=fill,drawbox=x=160:y=420:w=400:h=220:color=0xffbe0b@0.35:t=fill',
        '-c:v', 'libx264',
        '-pix_fmt', 'yuv420p',
        '-c:a', 'aac',
        '-shortest',
        str(video_path),
    ]
    import subprocess
    completed = subprocess.run(command, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr

    llm = AnthropicClipAssistant(api_key='', model='mock', use_mock=True, prompt_loader=PromptLoader())
    context = WorkflowContext(
        event_sink=InMemoryJobEventSink(),
        resolver=UploadResolver(settings.upload_dir),
        probe=MediaProbeService(),
        asr=MockASRService(settings.fixture_dir),
        frame_sampler=FrameSamplingService(settings.export_dir),
        ranker=HighlightRankingService(llm),
        clipper=RoughCutClipperService(settings.export_dir),
        subtitle_renderer=SubtitleRendererService(settings.export_dir),
        llm=llm,
        packager=ExportPackagerService(settings.export_dir),
    )
    workflow = ClipPilotWorkflow(context)
    await context.event_sink.create_job('job-1', '挑高光片段')

    result = await workflow.run(
        job_id='job-1',
        request=ClipPilotJobRequest(prompt='请挑出最适合做短视频的高光切片', uploaded_file_ids=['beefcafe']),
    )

    artifact_names = {artifact.name for artifact in result.package.artifacts}
    assert 'rough-cut-15s.mp4' in artifact_names
    assert 'rough-cut-30s.mp4' in artifact_names
    assert 'timeline-15s.json' in artifact_names
    assert 'timeline-30s.json' in artifact_names
    assert 'export_manifest.json' in artifact_names
    assert result.review.grounded is True
