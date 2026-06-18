import pytest

from app.agents.contracts import ClipPilotJobRequest, TranscriptChunk, TranscriptMetadata, UploadAsset
from app.agents.nodes import segment


@pytest.mark.asyncio
async def test_segment_node_merges_transcript_chunks() -> None:
    state = {
        'request': ClipPilotJobRequest(prompt='test'),
        'upload_assets': [UploadAsset(file_id='deadbeef', filename='demo.mp4', path='demo.mp4', duration_seconds=30, fps=30, width=720, height=1280)],
        'transcript': [
            TranscriptChunk(chunk_id='c1', start_seconds=0, end_seconds=3, text='第一句。', emphasis_score=0.7),
            TranscriptChunk(chunk_id='c2', start_seconds=3.2, end_seconds=6, text='第二句。', emphasis_score=0.75),
            TranscriptChunk(chunk_id='c3', start_seconds=8.5, end_seconds=12, text='第三句。', emphasis_score=0.8),
        ],
        'transcript_meta': TranscriptMetadata(provider='test', model='mock', has_speech=True, preferred_content_source='transcript'),
    }
    result = await segment.run(state)
    assert len(result['candidate_segments']) == 2


@pytest.mark.asyncio
async def test_segment_node_builds_visual_fallback_windows() -> None:
    state = {
        'request': ClipPilotJobRequest(prompt='test', desired_clip_count=3),
        'upload_assets': [UploadAsset(file_id='deadbeef', filename='demo.mp4', path='demo.mp4', duration_seconds=24, fps=30, width=720, height=1280)],
        'transcript': [],
        'transcript_meta': TranscriptMetadata(provider='test', model='mock', has_speech=False, preferred_content_source='visual'),
    }
    result = await segment.run(state)
    assert len(result['candidate_segments']) >= 3
    assert all(item.content_source == 'visual' for item in result['candidate_segments'])
