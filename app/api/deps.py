from __future__ import annotations

from functools import lru_cache

from app.agents.conversation.agent import ConversationAgent
from app.agents.conversation.contracts import InMemorySessionStore
from app.agents.graph import ClipPilotWorkflow, WorkflowContext
from app.agents.naming.graph import NamingContext, NamingWorkflow
from app.core.config import Settings, get_settings
from app.infrastructure.events.event_sink import InMemoryJobEventSink
from app.infrastructure.events.run_manager import JobRunManager
from app.infrastructure.llm.llm_client import LLMAssistant
from app.infrastructure.llm.prompt_loader import PromptLoader
from app.services.media.clipper import RoughCutClipperService
from app.services.media.export_packager import ExportPackagerService
from app.services.media.probe import MediaProbeService
from app.services.media.subtitle_renderer import SubtitleRendererService
from app.services.ranking.highlight_ranker import HighlightRankingService
from app.services.speech.asr import ASRService, LocalWhisperASRService, MockASRService
from app.services.storage import UploadResolver
from app.services.vision.frame_filter import FrameSamplingService


@lru_cache(maxsize=1)
def get_prompt_loader() -> PromptLoader:
    return PromptLoader()


@lru_cache(maxsize=1)
def get_settings_dependency() -> Settings:
    return get_settings()


@lru_cache(maxsize=1)
def get_event_sink() -> InMemoryJobEventSink:
    return InMemoryJobEventSink()


@lru_cache(maxsize=1)
def get_upload_resolver() -> UploadResolver:
    settings = get_settings()
    return UploadResolver(settings.upload_dir)


@lru_cache(maxsize=1)
def get_media_probe() -> MediaProbeService:
    return MediaProbeService()


@lru_cache(maxsize=1)
def get_asr_service() -> ASRService:
    settings = get_settings()
    if settings.use_mock_asr:
        return MockASRService(settings.fixture_dir)
    return LocalWhisperASRService(
        model_size=settings.asr_model,
        device=settings.asr_device,
        compute_type=settings.asr_compute_type,
        language_hint=settings.asr_language_hint,
        beam_size=settings.asr_beam_size,
        vad_filter=settings.asr_vad_filter,
        low_confidence_threshold=settings.asr_low_confidence_threshold,
    )


@lru_cache(maxsize=1)
def get_frame_sampler() -> FrameSamplingService:
    settings = get_settings()
    return FrameSamplingService(settings.export_dir)


@lru_cache(maxsize=1)
def get_llm() -> LLMAssistant:
    settings = get_settings()
    return LLMAssistant(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        vision_api_key=settings.llm_vision_api_key,
        vision_base_url=settings.llm_vision_base_url,
        vision_model=settings.llm_vision_model,
        use_mock=settings.use_mock_llm,
        prompt_loader=get_prompt_loader(),
    )


@lru_cache(maxsize=1)
def get_highlight_ranker() -> HighlightRankingService:
    return HighlightRankingService(get_llm())


@lru_cache(maxsize=1)
def get_clipper() -> RoughCutClipperService:
    settings = get_settings()
    return RoughCutClipperService(settings.export_dir)


@lru_cache(maxsize=1)
def get_subtitle_renderer() -> SubtitleRendererService:
    settings = get_settings()
    return SubtitleRendererService(settings.export_dir)


@lru_cache(maxsize=1)
def get_packager() -> ExportPackagerService:
    settings = get_settings()
    return ExportPackagerService(settings.export_dir)


@lru_cache(maxsize=1)
def get_workflow() -> ClipPilotWorkflow:
    context = WorkflowContext(
        event_sink=get_event_sink(),
        resolver=get_upload_resolver(),
        probe=get_media_probe(),
        asr=get_asr_service(),
        frame_sampler=get_frame_sampler(),
        ranker=get_highlight_ranker(),
        clipper=get_clipper(),
        subtitle_renderer=get_subtitle_renderer(),
        llm=get_llm(),
        packager=get_packager(),
    )
    return ClipPilotWorkflow(context)


@lru_cache(maxsize=1)
def get_run_manager() -> JobRunManager:
    return JobRunManager(event_sink=get_event_sink(), workflow=get_workflow())


@lru_cache(maxsize=1)
def get_naming_workflow() -> NamingWorkflow:
    settings = get_settings()
    context = NamingContext(
        resolver=get_upload_resolver(),
        probe=get_media_probe(),
        asr=get_asr_service(),
        llm=get_llm(),
        export_dir=settings.export_dir,
    )
    return NamingWorkflow(context)


@lru_cache(maxsize=1)
def get_session_store() -> InMemorySessionStore:
    return InMemorySessionStore()


@lru_cache(maxsize=1)
def get_conversation_agent() -> ConversationAgent:
    return ConversationAgent(
        session_store=get_session_store(),
        run_manager=get_run_manager(),
        naming_workflow=get_naming_workflow(),
        event_sink=get_event_sink(),
        llm=get_llm(),
    )
