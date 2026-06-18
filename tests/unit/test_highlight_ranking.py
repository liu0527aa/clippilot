import pytest

from app.agents.contracts import CandidateSegment, TranscriptChunk, VisualCue
from app.infrastructure.llm.anthropic_client import AnthropicClipAssistant
from app.infrastructure.llm.prompt_loader import PromptLoader
from app.services.ranking.highlight_ranker import HighlightRankingService


@pytest.mark.asyncio
async def test_highlight_ranker_returns_mock_highlights() -> None:
    llm = AnthropicClipAssistant(api_key='', model='mock', use_mock=True, prompt_loader=PromptLoader())
    ranker = HighlightRankingService(llm)
    result = await ranker.rank(
        prompt='挑选适合短视频的高光片段',
        transcript=[TranscriptChunk(chunk_id='chunk-1', start_seconds=0, end_seconds=8, text='卖点很强')],
        candidate_segments=[
            CandidateSegment(
                segment_id='segment-1',
                start_seconds=0,
                end_seconds=8,
                transcript_summary='3分钟视频里最值得保留的是开头对核心能力的解释',
                transcript_chunk_ids=['chunk-1'],
                visual_cue_ids=['cue-1'],
                hook_score=0.9,
                relevance_score=0.88,
            )
        ],
        visual_cues=[VisualCue(cue_id='cue-1', start_seconds=0, end_seconds=8, summary='人物特写', keyframe_paths=[])],
    )
    assert result
    assert result[0].score > 0.5
    assert result[0].title != '高光片段 1'
