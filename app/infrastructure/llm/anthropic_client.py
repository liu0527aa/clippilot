from __future__ import annotations

import base64
import json
import logging
import re
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from app.agents.contracts import HighlightClip, PackagingSuggestion, ReviewChecklist, VisualCue
from app.infrastructure.llm.prompt_loader import PromptLoader

try:
    from anthropic import AsyncAnthropic
except ImportError:  # pragma: no cover
    AsyncAnthropic = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)
SchemaT = TypeVar("SchemaT", bound=BaseModel)


class AnthropicClipAssistant:
    def __init__(self, *, api_key: str, model: str, use_mock: bool, prompt_loader: PromptLoader | None = None) -> None:
        self.model = model
        self.use_mock = use_mock or not api_key or AsyncAnthropic is None
        self.prompt_loader = prompt_loader or PromptLoader()
        self._client = None if self.use_mock else AsyncAnthropic(api_key=api_key)

    async def rank_highlights(self, *, prompt: str, candidates: list[dict[str, Any]]) -> list[HighlightClip]:
        if self.use_mock:
            intent = _detect_intent(prompt)
            ranked = []
            for index, candidate in enumerate(candidates[:3]):
                summary = str(
                    candidate.get("preferred_summary")
                    or candidate.get("transcript_summary")
                    or candidate.get("visual_summary")
                    or ""
                ).strip()
                title = _build_highlight_title(summary=summary, fallback_index=index + 1)
                rationale, style_tag = _build_rationale(intent=intent, summary=summary, index=index)
                ranked.append(
                    HighlightClip(
                        clip_id=f"clip-{index + 1}",
                        start_seconds=float(candidate["start_seconds"]),
                        end_seconds=float(candidate["end_seconds"]),
                        duration_seconds=float(candidate["end_seconds"] - candidate["start_seconds"]),
                        title=title,
                        rationale=rationale,
                        score=0.9 - index * 0.08,
                        style_tag=style_tag,
                        transcript_excerpt=summary,
                        evidence_excerpt=summary,
                    )
                )
            return ranked

        template = self.prompt_loader.load("highlight_ranker", "Return valid JSON only.")
        result = await self._call_json(
            prompt=template,
            payload={"user_prompt": prompt, "candidates": candidates},
            schema=_HighlightEnvelope,
        )
        return result.highlights

    async def generate_packaging(self, *, highlights: list[HighlightClip], prompt: str = "") -> list[PackagingSuggestion]:
        if self.use_mock:
            intent = _detect_intent(prompt)
            packaging = []
            for item in highlights:
                core = _normalize_phrase(item.title)
                transcript_hint = _extract_focus_phrase(item.evidence_excerpt or item.transcript_excerpt)
                title, cover_copy, hashtags, publish_note = _build_packaging(intent=intent, core=core, transcript_hint=transcript_hint)
                packaging.append(
                    PackagingSuggestion(
                        title=title,
                        cover_copy=cover_copy,
                        hashtags=hashtags,
                        publish_note=publish_note,
                    )
                )
            return packaging

        template = self.prompt_loader.load("packaging", "Return valid JSON only.")
        result = await self._call_json(
            prompt=template,
            payload={"user_prompt": prompt, "highlights": [item.model_dump(mode="json") for item in highlights]},
            schema=_PackagingEnvelope,
        )
        return result.packaging

    async def describe_visual_segments(self, *, prompt: str, cues: list[VisualCue]) -> list[str]:
        if not cues:
            return []
        if self.use_mock:
            return [
                f"画面片段 {index + 1} 展示了稳定的主体镜头和演示动作，可作为无音轨时的高光候选。"
                for index, _ in enumerate(cues)
            ]

        summaries = []
        template = self.prompt_loader.load("visual_fallback", "Return valid JSON only.")
        for cue in cues:
            text_prompt = (
                f"{template}\n"
                f"用户目标：{prompt}\n"
                '请基于这些关键帧，总结这个片段最值得保留的视觉内容。返回 JSON {"summary": "..."}。'
            )
            content_blocks: list[dict[str, Any]] = [{"type": "text", "text": text_prompt}]
            for image_path in cue.keyframe_paths[:2]:
                content_blocks.append(_image_block(Path(image_path)))
            response = await self._client.messages.create(
                model=self.model,
                max_tokens=400,
                messages=[{"role": "user", "content": content_blocks}],
            )
            chunks = [getattr(block, "text", "") for block in response.content if getattr(block, "text", None)]
            raw_text = "\n".join(chunks)
            match = re.search(r"(\{.*\})", raw_text, re.S)
            if not match:
                summaries.append("该片段包含可用于标题生成的视觉关键信息。")
                continue
            payload = json.loads(match.group(1))
            summaries.append(str(payload.get("summary") or "该片段包含可用于标题生成的视觉关键信息。"))
        return summaries

    async def review_package(self, *, highlights: list[HighlightClip], artifact_names: list[str]) -> ReviewChecklist:
        if self.use_mock:
            warnings = []
            if len(highlights) < 2:
                warnings.append("候选高光片段过少，建议重新放宽筛选条件。")
            return ReviewChecklist(grounded=True, pacing_score=0.89, warnings=warnings)

        template = self.prompt_loader.load("reviewer", "Return valid JSON only.")
        return await self._call_json(
            prompt=template,
            payload={
                "highlights": [item.model_dump(mode="json") for item in highlights],
                "artifacts": artifact_names,
            },
            schema=ReviewChecklist,
        )

    async def _call_json(self, *, prompt: str, payload: dict[str, Any], schema: type[SchemaT]) -> SchemaT:
        assert self._client is not None
        response = await self._client.messages.create(
            model=self.model,
            max_tokens=1800,
            system=prompt,
            messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
        )
        chunks = [getattr(block, "text", "") for block in response.content if getattr(block, "text", None)]
        raw_text = "\n".join(chunks)
        match = re.search(r"(\{.*\})", raw_text, re.S)
        if not match:
            raise ValueError("Model response does not contain valid JSON")
        return schema.model_validate(json.loads(match.group(1)))


class _HighlightEnvelope(BaseModel):
    highlights: list[HighlightClip]


class _PackagingEnvelope(BaseModel):
    packaging: list[PackagingSuggestion]


def _build_highlight_title(*, summary: str, fallback_index: int) -> str:
    cleaned = _normalize_phrase(summary)
    if cleaned:
        return cleaned[:24]
    return f"高光片段 {fallback_index}"


def _extract_focus_phrase(text: str) -> str:
    cleaned = _normalize_phrase(text)
    if not cleaned:
        return "核心亮点"
    if len(cleaned) <= 20:
        return cleaned
    return cleaned[:20] + "…"


def _normalize_phrase(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    cleaned = cleaned.replace("。", "").replace("，", " ").replace(",", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _detect_intent(prompt: str) -> str:
    """Detect the user's primary intent from their prompt.

    Returns one of: 'title', 'subtitle', 'highlight', 'summary', 'general'.
    """
    lower = prompt.lower()
    # title / 标题
    if any(kw in lower for kw in ("标题", "题目", "命名", "起名", "取名", "取个名", "给视频", "title", "headline", "name it", "name the")):
        return "title"
    # subtitle / 字幕
    if any(kw in lower for kw in ("字幕", "subtitle", "caption", "台词")):
        return "subtitle"
    # summary / 摘要/总结
    if any(kw in lower for kw in ("总结", "摘要", "概要", "summary", "summarize", "概括", "梗概")):
        return "summary"
    # highlight / 高光/切片
    if any(kw in lower for kw in ("高光", "切片", "片段", "精华", "highlight", "clip", "clip out", "精选")):
        return "highlight"
    return "general"


def _build_rationale(*, intent: str, summary: str, index: int) -> tuple[str, str]:
    """Build a rationale and style_tag that matches the user's intent."""
    if intent == "title":
        return (
            "这段内容的主题鲜明，可以用作视频标题的灵感来源。" if index == 0
            else "这段内容提供了另一个可提炼标题的角度。",
            "title-ready",
        )
    if intent == "subtitle":
        return (
            "这段语音内容完整、语义连贯，适合直接生成字幕。" if index == 0
            else "这段内容同样适合作为字幕素材。",
            "subtitle-ready",
        )
    if intent == "summary":
        return (
            "这段内容涵盖了视频的核心信息点，适合做内容摘要。" if index == 0
            else "这段内容补充了另一个重要信息点。",
            "summary-ready",
        )
    # default / highlight / general
    return (
        "这段内容更集中、更像一句可以独立传播的短视频信息点，适合做高光切片。" if index == 0
        else "这段内容同样具备独立传播潜力。",
        "hook-heavy",
    )


def _build_packaging(*, intent: str, core: str, transcript_hint: str) -> tuple[str, str, list[str], str]:
    """Build packaging suggestion that matches the user's intent."""
    if intent == "title":
        # 用户想要标题 → 直接输出标题建议，不带"高光切片版"后缀
        return (
            core,
            f"视频主题：{transcript_hint}",
            ["#视频标题", "#标题建议", "#内容提炼"],
            "基于视频真实内容生成，可继续人工微调标题。",
        )
    if intent == "subtitle":
        return (
            f"{core}｜字幕版",
            f"字幕提炼：{transcript_hint}",
            ["#字幕生成", "#视频字幕", "#内容提炼"],
            "基于真实语音内容生成字幕，可继续人工微调。",
        )
    if intent == "summary":
        return (
            f"{core}｜内容摘要",
            f"核心要点：{transcript_hint}",
            ["#内容摘要", "#视频总结", "#内容提炼"],
            "基于视频真实内容生成摘要，可继续人工微调。",
        )
    # default / highlight / general
    return (
        f"{core}｜高光切片版",
        f"快速看懂：{transcript_hint}",
        ["#视频智能剪辑", "#高光切片", "#内容提炼"],
        "优先依据真实语音或画面内容生成，可继续人工微调标题。",
    )


def _image_block(path: Path) -> dict[str, Any]:
    media_type = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    data = base64.b64encode(path.read_bytes()).decode("utf-8")
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": media_type,
            "data": data,
        },
    }
