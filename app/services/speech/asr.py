from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol

from app.agents.contracts import TranscriptChunk, TranscriptMetadata, TranscriptResult, UploadAsset

try:  # pragma: no cover
    from faster_whisper import WhisperModel
except ImportError:  # pragma: no cover
    WhisperModel = None  # type: ignore[assignment]


class ASRService(Protocol):
    def transcribe(self, asset: UploadAsset) -> TranscriptResult: ...


class MockASRService:
    """Load transcript fixtures or synthesize transcript chunks for arbitrary uploaded videos."""

    def __init__(self, fixture_dir: Path) -> None:
        self.fixture_dir = fixture_dir

    def transcribe(self, asset: UploadAsset) -> TranscriptResult:
        fixture_path = self.fixture_dir / f"{Path(asset.filename).stem}.transcript.json"
        if fixture_path.exists():
            payload = json.loads(fixture_path.read_text(encoding='utf-8'))
            chunks = [TranscriptChunk.model_validate(item) for item in payload['chunks']]
            metadata = TranscriptMetadata(
                provider='fixture',
                model='mock-fixture',
                detected_language='zh',
                average_confidence=_average_confidence(chunks),
                has_speech=bool(chunks),
                preferred_content_source='transcript',
            )
            return TranscriptResult(chunks=chunks, metadata=metadata)

        topic = self._derive_topic(asset.filename)
        topic_label = self._topic_label(topic)
        segments = [
            f'这段视频主要在介绍 {topic_label} 的核心信息和使用场景。',
            f'中段内容重点说明了 {topic_label} 的关键差异点、亮点以及适合的用户人群。',
            f'如果要做短视频切片，最适合保留的是能够快速说明 {topic_label} 价值的那部分表达。',
            f'后半段内容更适合作为补充说明，用于增强观众对 {topic_label} 的理解。',
            f'最后可以把 {topic_label} 的结论和行动建议压缩成更直接的收尾。',
        ]
        chunks = []
        for index, text in enumerate(segments, start=1):
            start = float((index - 1) * 10)
            end = float(start + 8)
            chunks.append(
                TranscriptChunk(
                    chunk_id=f'chunk-{index}',
                    start_seconds=start,
                    end_seconds=end,
                    text=text,
                    speaker='speaker-1',
                    emphasis_score=0.68 + index * 0.05,
                    confidence=0.66 + index * 0.03,
                    language='zh',
                )
            )
        metadata = TranscriptMetadata(
            provider='mock',
            model='filename-fallback',
            detected_language='zh',
            average_confidence=_average_confidence(chunks),
            has_speech=True,
            warnings=['正在使用 mock transcript。'],
            preferred_content_source='transcript',
        )
        return TranscriptResult(chunks=chunks, metadata=metadata)

    @staticmethod
    def _derive_topic(filename: str) -> str:
        stem = Path(filename).stem.lower()
        stem = re.sub(r'^[0-9a-f]{8}__', '', stem)
        stem = re.sub(r'[_\-]+', ' ', stem)
        stem = re.sub(r'\s+', ' ', stem).strip()
        return stem or '视频内容'

    @staticmethod
    def _topic_label(topic: str) -> str:
        normalized = topic.strip()
        return normalized if normalized else '视频内容'


class LocalWhisperASRService:
    """Transcribe uploaded video audio with local faster-whisper and return transcript metadata."""

    def __init__(
        self,
        *,
        model_size: str,
        device: str,
        compute_type: str,
        language_hint: str | None,
        beam_size: int,
        vad_filter: bool,
        low_confidence_threshold: float,
        ffmpeg_bin: str = 'ffmpeg',
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.language_hint = language_hint
        self.beam_size = beam_size
        self.vad_filter = vad_filter
        self.low_confidence_threshold = low_confidence_threshold
        self.ffmpeg_bin = ffmpeg_bin
        self._model = None

    def transcribe(self, asset: UploadAsset) -> TranscriptResult:
        if not asset.has_audio:
            return TranscriptResult(
                chunks=[],
                metadata=TranscriptMetadata(
                    provider='local-whisper',
                    model=self.model_size,
                    detected_language=self.language_hint,
                    average_confidence=None,
                    has_speech=False,
                    warnings=['视频没有音轨，已切换为基于画面内容的降级路径。'],
                    preferred_content_source='visual',
                ),
            )
        try:
            audio_path = self._extract_audio(asset)
            model = self._get_model()
            segments, info = model.transcribe(
                audio_path,
                language=self.language_hint,
                beam_size=self.beam_size,
                vad_filter=self.vad_filter,
                word_timestamps=False,
            )
            chunks: list[TranscriptChunk] = []
            for index, segment in enumerate(segments, start=1):
                text = str(getattr(segment, 'text', '')).strip()
                if not text:
                    continue
                confidence = _avg_logprob_to_confidence(getattr(segment, 'avg_logprob', None))
                chunks.append(
                    TranscriptChunk(
                        chunk_id=f'chunk-{index}',
                        start_seconds=float(getattr(segment, 'start', 0.0)),
                        end_seconds=float(getattr(segment, 'end', 0.0)),
                        text=text,
                        speaker=None,
                        emphasis_score=_emphasis_from_text(text),
                        confidence=confidence,
                        language=getattr(info, 'language', self.language_hint),
                    )
                )
            average_confidence = _average_confidence(chunks)
            warnings = []
            preferred_content_source = 'transcript'
            has_speech = bool(chunks)
            if not has_speech:
                warnings.append('Whisper 没有识别到有效语音内容，已切换为画面降级路径。')
                preferred_content_source = 'visual'
            elif average_confidence is not None and average_confidence < self.low_confidence_threshold:
                warnings.append('ASR 置信度较低，标题和包装将优先参考视频画面。')
                preferred_content_source = 'visual'
            metadata = TranscriptMetadata(
                provider='local-whisper',
                model=self.model_size,
                detected_language=getattr(info, 'language', self.language_hint),
                average_confidence=average_confidence,
                has_speech=has_speech,
                warnings=warnings,
                preferred_content_source=preferred_content_source,
            )
            return TranscriptResult(chunks=chunks, metadata=metadata)
        except Exception as exc:  # pragma: no cover - runtime fallback path
            return TranscriptResult(
                chunks=[],
                metadata=TranscriptMetadata(
                    provider='local-whisper',
                    model=self.model_size,
                    detected_language=self.language_hint,
                    average_confidence=None,
                    has_speech=False,
                    warnings=[f'Whisper 转写失败：{exc}，已切换为画面降级路径。'],
                    preferred_content_source='visual',
                ),
            )
        finally:
            try:
                if 'audio_path' in locals() and Path(audio_path).exists():
                    Path(audio_path).unlink()
            except OSError:
                pass

    def _get_model(self):
        if WhisperModel is None:
            raise RuntimeError('faster-whisper is not installed')
        if self._model is None:
            self._model = WhisperModel(self.model_size, device=self.device, compute_type=self.compute_type)
        return self._model

    def _extract_audio(self, asset: UploadAsset) -> str:
        ffmpeg_bin = shutil.which(self.ffmpeg_bin)
        if ffmpeg_bin is None:
            raise RuntimeError('ffmpeg is not installed or not available on PATH')
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as handle:
            audio_path = handle.name
        command = [
            ffmpeg_bin,
            '-y',
            '-i', asset.path,
            '-vn',
            '-ac', '1',
            '-ar', '16000',
            '-c:a', 'pcm_s16le',
            audio_path,
        ]
        completed = subprocess.run(command, capture_output=True, text=True)
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or 'ffmpeg audio extraction failed')
        return audio_path


def _average_confidence(chunks: list[TranscriptChunk]) -> float | None:
    confidences = [chunk.confidence for chunk in chunks if chunk.confidence is not None]
    if not confidences:
        return None
    return round(sum(confidences) / len(confidences), 3)


def _avg_logprob_to_confidence(avg_logprob: float | None) -> float | None:
    if avg_logprob is None:
        return None
    confidence = max(0.0, min(1.0, (float(avg_logprob) + 2.0) / 2.0))
    return round(confidence, 3)


def _emphasis_from_text(text: str) -> float:
    base = 0.65
    if '！' in text or '!' in text:
        base += 0.1
    if len(text) > 18:
        base += 0.05
    return min(base, 0.95)
