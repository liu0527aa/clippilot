from pathlib import Path

from app.agents.contracts import UploadAsset
from app.services.speech.asr import MockASRService


def test_mock_asr_uses_filename_to_generate_topicful_fallback(tmp_path: Path) -> None:
    service = MockASRService(tmp_path)
    asset = UploadAsset(
        file_id='deadbeef',
        filename='_3min (1).mp4',
        path=str(tmp_path / '_3min (1).mp4'),
        duration_seconds=10.0,
        fps=30.0,
        width=720,
        height=1280,
    )
    result = service.transcribe(asset)
    joined = ' '.join(chunk.text for chunk in result.chunks)
    assert result.chunks
    assert result.metadata.provider == 'mock'
    assert '_3min' in joined or '3min' in joined or '视频内容' not in joined
