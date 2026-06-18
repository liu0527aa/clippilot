from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from app.agents.contracts import ClipPilotJobRequest, ClipPilotJobResult
from app.agents.nodes import intake, package, rank_highlights, review_output, rough_cut, sample_frames, segment, subtitle, transcribe
from app.agents.state import ClipPilotState
from app.core.events import JobEvent, JobEventType
from app.infrastructure.events.event_sink import InMemoryJobEventSink
from app.infrastructure.llm.llm_client import LLMAssistant
from app.services.media.clipper import RoughCutClipperService
from app.services.media.export_packager import ExportPackagerService
from app.services.media.probe import MediaProbeService
from app.services.media.subtitle_renderer import SubtitleRendererService
from app.services.ranking.highlight_ranker import HighlightRankingService
from app.services.speech.asr import ASRService
from app.services.storage import UploadResolver
from app.services.vision.frame_filter import FrameSamplingService

try:  # pragma: no cover
    from langgraph.graph import END, START, StateGraph
except ImportError:  # pragma: no cover
    END = START = None
    StateGraph = None

logger = logging.getLogger(__name__)
StageHandler = Callable[[ClipPilotState], Awaitable[dict[str, Any]]]


@dataclass(slots=True)
class WorkflowContext:
    event_sink: InMemoryJobEventSink
    resolver: UploadResolver
    probe: MediaProbeService
    asr: ASRService
    frame_sampler: FrameSamplingService
    ranker: HighlightRankingService
    clipper: RoughCutClipperService
    subtitle_renderer: SubtitleRendererService
    llm: LLMAssistant
    packager: ExportPackagerService


class ClipPilotWorkflow:
    def __init__(self, context: WorkflowContext) -> None:
        self.context = context
        self._compiled_graph = self._build_graph() if StateGraph is not None else None

    async def run(self, *, job_id: str, request: ClipPilotJobRequest) -> ClipPilotJobResult:
        initial_state: ClipPilotState = {'job_id': job_id, 'request': request}
        if self._compiled_graph is not None:
            final_state = await self._compiled_graph.ainvoke(initial_state)
        else:
            logger.warning('langgraph is unavailable; using sequential fallback execution')
            final_state = await self._run_sequential(initial_state)

        package_payload = final_state['package']
        for artifact in package_payload.artifacts:
            await self.context.event_sink.add_artifact(job_id, artifact.path)
            await self._emit(
                job_id=job_id,
                stage='export',
                event_type=JobEventType.artifact_created,
                message=f'Generated artifact: {artifact.name}',
                data={'artifact': artifact.model_dump(mode='json')},
            )

        result = ClipPilotJobResult(
            job_id=job_id,
            transcript=final_state.get('transcript', []),
            transcript_meta=final_state.get('transcript_meta'),
            candidate_segments=final_state.get('candidate_segments', []),
            ranked_clips=final_state.get('ranked_clips', []),
            package=package_payload,
            review=final_state['review'],
        )
        await self._emit(
            job_id=job_id,
            stage='job',
            event_type=JobEventType.job_succeeded,
            message='ClipPilot job completed successfully.',
            data=result.model_dump(mode='json'),
        )
        return result

    def _build_graph(self):
        graph = StateGraph(ClipPilotState)
        graph.add_node('intake', self._intake)
        graph.add_node('transcribe', self._transcribe)
        graph.add_node('segment', self._segment)
        graph.add_node('sample_frames', self._sample_frames)
        graph.add_node('rank_highlights', self._rank_highlights)
        graph.add_node('rough_cut', self._rough_cut)
        graph.add_node('subtitle', self._subtitle)
        graph.add_node('package', self._package)
        graph.add_node('review_output', self._review_output)

        graph.add_edge(START, 'intake')
        graph.add_edge('intake', 'transcribe')
        graph.add_edge('transcribe', 'segment')
        graph.add_edge('segment', 'sample_frames')
        graph.add_edge('sample_frames', 'rank_highlights')
        graph.add_edge('rank_highlights', 'rough_cut')
        graph.add_edge('rough_cut', 'subtitle')
        graph.add_edge('subtitle', 'package')
        graph.add_edge('package', 'review_output')
        graph.add_edge('review_output', END)
        return graph.compile()

    async def _run_sequential(self, state: ClipPilotState) -> ClipPilotState:
        for handler in [
            self._intake,
            self._transcribe,
            self._segment,
            self._sample_frames,
            self._rank_highlights,
            self._rough_cut,
            self._subtitle,
            self._package,
            self._review_output,
        ]:
            state.update(await handler(state))
        return state

    async def _run_stage(self, stage: str, state: ClipPilotState, handler: StageHandler) -> dict[str, Any]:
        await self._emit(job_id=state['job_id'], stage=stage, event_type=JobEventType.stage_started, message=f'Stage {stage} started.', data={})
        update = await handler(state)
        await self._emit_insight(stage=stage, state=state, update=update)
        await self._emit(
            job_id=state['job_id'],
            stage=stage,
            event_type=JobEventType.stage_completed,
            message=f'Stage {stage} completed.',
            data=self._dump_payload(update),
        )
        return update

    async def _intake(self, state: ClipPilotState) -> dict[str, Any]:
        return await self._run_stage('intake', state, lambda current: intake.run(current, resolver=self.context.resolver, probe=self.context.probe))

    async def _transcribe(self, state: ClipPilotState) -> dict[str, Any]:
        return await self._run_stage('transcribe', state, lambda current: transcribe.run(current, asr=self.context.asr))

    async def _segment(self, state: ClipPilotState) -> dict[str, Any]:
        return await self._run_stage('segment', state, segment.run)

    async def _sample_frames(self, state: ClipPilotState) -> dict[str, Any]:
        return await self._run_stage('sample_frames', state, lambda current: sample_frames.run(current, sampler=self.context.frame_sampler, llm=self.context.llm))

    async def _rank_highlights(self, state: ClipPilotState) -> dict[str, Any]:
        return await self._run_stage('rank_highlights', state, lambda current: rank_highlights.run(current, ranker=self.context.ranker))

    async def _rough_cut(self, state: ClipPilotState) -> dict[str, Any]:
        return await self._run_stage('rough_cut', state, lambda current: rough_cut.run(current, clipper=self.context.clipper))

    async def _subtitle(self, state: ClipPilotState) -> dict[str, Any]:
        return await self._run_stage('subtitle', state, lambda current: subtitle.run(current, renderer=self.context.subtitle_renderer))

    async def _package(self, state: ClipPilotState) -> dict[str, Any]:
        return await self._run_stage('package', state, lambda current: package.run(current, llm=self.context.llm, packager=self.context.packager))

    async def _review_output(self, state: ClipPilotState) -> dict[str, Any]:
        return await self._run_stage('review_output', state, lambda current: review_output.run(current, llm=self.context.llm))

    async def _emit(self, *, job_id: str, stage: str, event_type: JobEventType, message: str, data: dict[str, Any]) -> None:
        await self.context.event_sink.append_event(JobEvent(job_id=job_id, type=event_type, stage=stage, message=message, data=data))

    async def _emit_insight(self, *, stage: str, state: ClipPilotState, update: dict[str, Any]) -> None:
        job_id = state['job_id']
        if stage == 'transcribe':
            transcript = update.get('transcript', [])
            data = {'transcript': [item.model_dump(mode='json') for item in transcript]}
            if update.get('transcript_meta') is not None:
                data['transcript_meta'] = update['transcript_meta'].model_dump(mode='json')
            await self._emit(job_id=job_id, stage=stage, event_type=JobEventType.insight, message=f'Generated {len(transcript)} transcript chunks.', data=data)
        elif stage == 'segment':
            segments = update.get('candidate_segments', [])
            await self._emit(job_id=job_id, stage=stage, event_type=JobEventType.insight, message=f'Prepared {len(segments)} candidate segments.', data={'candidate_segments': [item.model_dump(mode='json') for item in segments]})
        elif stage == 'sample_frames':
            cues = update.get('visual_cues', [])
            await self._emit(job_id=job_id, stage=stage, event_type=JobEventType.insight, message=f'Sampled {len(cues)} visual cues.', data={'visual_cues': [item.model_dump(mode='json') for item in cues]})
        elif stage == 'rank_highlights':
            highlights = update.get('ranked_clips', [])
            await self._emit(job_id=job_id, stage=stage, event_type=JobEventType.insight, message=f'Ranked {len(highlights)} highlight clips.', data={'ranked_clips': [item.model_dump(mode='json') for item in highlights]})
        elif stage == 'package':
            package_payload = update['package']
            await self._emit(job_id=job_id, stage=stage, event_type=JobEventType.insight, message='Prepared packaging suggestions and export manifest.', data={'package': package_payload.model_dump(mode='json')})
        elif stage == 'review_output':
            review = update['review']
            await self._emit(job_id=job_id, stage=stage, event_type=JobEventType.insight, message=f'Review pacing score: {review.pacing_score:.2f}.', data=review.model_dump(mode='json'))

    @staticmethod
    def _dump_payload(update: dict[str, Any]) -> dict[str, Any]:
        dumped = {}
        for key, value in update.items():
            if hasattr(value, 'model_dump'):
                dumped[key] = value.model_dump(mode='json')
            elif isinstance(value, list):
                dumped[key] = [item.model_dump(mode='json') if hasattr(item, 'model_dump') else item for item in value]
            else:
                dumped[key] = value
        return dumped
