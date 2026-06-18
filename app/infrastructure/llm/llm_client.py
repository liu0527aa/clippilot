from __future__ import annotations

import base64
import json
import logging
import re
from pathlib import Path
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from app.agents.contracts import HighlightClip, PackagingSuggestion, ReviewChecklist, TitleCandidate, VisualCue
from app.infrastructure.llm.prompt_loader import PromptLoader

logger = logging.getLogger(__name__)
SchemaT = TypeVar("SchemaT", bound=BaseModel)


def _make_http(base_url: str, api_key: str) -> httpx.AsyncClient:
    headers: dict[str, str] = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if "openrouter.ai" in base_url:
        headers["HTTP-Referer"] = "http://localhost"
        headers["X-Title"] = "clippilot"
    return httpx.AsyncClient(
        base_url=base_url.rstrip("/"),
        headers=headers,
        timeout=httpx.Timeout(120.0, connect=10.0),
    )


class LLMAssistant:
    """LLM client using OpenAI-compatible chat/completions API.

    Supports two endpoints:
    - **text model** — for ranking, packaging, review (rank_highlights, generate_packaging, review_package)
    - **vision model** — for visual frame analysis (describe_visual_segments)

    Both use the same /chat/completions interface but can point to different providers.
    """

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        vision_api_key: str = "",
        vision_base_url: str = "",
        vision_model: str = "",
        use_mock: bool,
        prompt_loader: PromptLoader | None = None,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        # Vision model — falls back to text model if not provided
        self.vision_model = vision_model or model
        self.vision_base_url = (vision_base_url or base_url).rstrip("/")
        self.use_mock = use_mock or not api_key
        self.prompt_loader = prompt_loader or PromptLoader()
        self._http = _make_http(self.base_url, api_key)
        # Vision HTTP client: use separate credentials if provided
        vision_key = vision_api_key or api_key
        self._vision_http = (
            _make_http(self.vision_base_url, vision_key)
            if (vision_base_url and vision_key != api_key) or vision_api_key
            else self._http  # reuse same client if no separate vision config
        )

    # ── Public API ──────────────────────────────────────────────

    async def rank_highlights(self, *, prompt: str, candidates: list[dict[str, Any]]) -> list[HighlightClip]:
        if self.use_mock:
            return self._mock_rank_highlights(prompt=prompt, candidates=candidates)

        template = self.prompt_loader.load("highlight_ranker", "Return valid JSON only.")
        result = await self._call_json(
            system=template,
            payload={"user_prompt": prompt, "candidates": candidates},
            schema=_HighlightEnvelope,
        )
        return result.highlights

    async def generate_packaging(self, *, highlights: list[HighlightClip], prompt: str = "") -> list[PackagingSuggestion]:
        if self.use_mock:
            return self._mock_generate_packaging(highlights=highlights, prompt=prompt)

        template = self.prompt_loader.load("packaging", "Return valid JSON only.")
        result = await self._call_json(
            system=template,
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
            raw_text = await self._chat_single(
                model=self.vision_model,
                http_client=self._vision_http,
                messages=[{"role": "user", "content": content_blocks}],
                max_tokens=400,
            )
            match = re.search(r"(\{.*\})", raw_text, re.S)
            if not match:
                summaries.append("该片段包含可用于标题生成的视觉关键信息。")
                continue
            try:
                payload = json.loads(match.group(1))
                summaries.append(str(payload.get("summary") or "该片段包含可用于标题生成的视觉关键信息。"))
            except json.JSONDecodeError:
                summaries.append("该片段包含可用于标题生成的视觉关键信息。")
        return summaries

    async def review_package(self, *, highlights: list[HighlightClip], artifact_names: list[str]) -> ReviewChecklist:
        if self.use_mock:
            warnings = []
            if len(highlights) < 2:
                warnings.append("候选高光片段过少，建议重新放宽筛选条件。")
            return ReviewChecklist(grounded=True, pacing_score=0.89, warnings=warnings)

        template = self.prompt_loader.load("reviewer", "Return valid JSON only.")
        return await self._call_json(
            system=template,
            payload={
                "highlights": [item.model_dump(mode="json") for item in highlights],
                "artifacts": artifact_names,
            },
            schema=ReviewChecklist,
        )

    async def suggest_titles(
        self,
        *,
        prompt: str,
        transcript_text: str,
        frame_paths: list[str],
        count: int = 5,
    ) -> list[TitleCandidate]:
        if self.use_mock:
            return self._mock_suggest_titles(count=count)

        template = self.prompt_loader.load("naming", "你是标题生成助手。Return valid JSON only.")

        text_parts = [template, f"\n用户需求：{prompt}", f"\n请生成 {count} 个标题候选。"]
        if transcript_text.strip():
            text_parts.append(f"\n视频转写内容（节选）：{transcript_text[:2000]}")
        if frame_paths:
            text_parts.append(f"\n以下是从视频均匀抽取的 {len(frame_paths)} 个关键帧：")

        content_blocks: list[dict[str, Any]] = [{"type": "text", "text": "".join(text_parts)}]
        for fp in frame_paths[:4]:
            p = Path(fp)
            if p.exists():
                content_blocks.append(_image_block(p))

        use_vision = bool(frame_paths)
        raw_text = await self._chat_single(
            model=self.vision_model if use_vision else self.model,
            http_client=self._vision_http if use_vision else self._http,
            messages=[{"role": "user", "content": content_blocks}],
            max_tokens=1200,
        )

        # strip optional markdown code fence
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

        match = re.search(r"(\{.*\})", cleaned, re.S)
        if not match:
            return self._mock_suggest_titles(count=count)
        try:
            data = json.loads(match.group(1))
            return [TitleCandidate(**item) for item in data.get("titles", [])]
        except (json.JSONDecodeError, ValueError, TypeError):
            return self._mock_suggest_titles(count=count)

    async def generate_chat_response(
        self,
        *,
        messages: list[dict[str, str]],
        intent: str = "general",
        has_video: bool = False,
    ) -> str:
        if self.use_mock:
            return _mock_chat_response(intent=intent, has_video=has_video)
        system = (
            "你是 ClipPilot，一个专业的 AI 视频剪辑助手。"
            f"当前用户意图：{intent}。"
            "请用简洁、友好的中文回复，引导用户完成视频处理任务。"
        )
        full_messages = [{"role": "system", "content": system}] + messages[-10:]
        return await self._chat_single(messages=full_messages, max_tokens=512)

    def _mock_suggest_titles(self, *, count: int = 5) -> list[TitleCandidate]:
        templates = [
            ("这个视频你一定要看完", "悬念型", "结尾反转，激发好奇"),
            ("没想到还能这样做", "口语型", "反常识，引发共鸣"),
            ("看完这个我哭了", "情感型", "情绪共鸣，高传播"),
            ("原来如此简单，早点知道就好了", "信息型", "实用价值明确"),
            ("太震惊了，赶紧收藏", "热点型", "强互动号召"),
        ]
        return [
            TitleCandidate(title=t, style=s, rationale=r)
            for t, s, r in templates[:count]
        ]

    # ── OpenAI-compatible API calls ─────────────────────────────

    async def _chat_single(
        self,
        *,
        messages: list[dict[str, Any]],
        max_tokens: int = 1800,
        model: str | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> str:
        """Send a chat completion request and return the assistant's text content."""
        body: dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0.3,
        }
        client = http_client or self._http
        logger.info("LLM request: model=%s messages=%d", body["model"], len(messages))
        try:
            response = await client.post("/chat/completions", json=body)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error("LLM API error: status=%d body=%s", exc.response.status_code, exc.response.text[:500])
            raise
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        logger.info("LLM response: %d chars", len(content))
        return content

    async def _call_json(self, *, system: str, payload: dict[str, Any], schema: type[SchemaT]) -> SchemaT:
        """Send a system+user message pair, parse the response as JSON matching the pydantic schema."""
        raw_text = await self._chat_single(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
        )
        match = re.search(r"(\{.*\})", raw_text, re.S)
        if not match:
            raise ValueError(f"Model response does not contain valid JSON. Raw response: {raw_text[:500]}")
        return schema.model_validate(json.loads(match.group(1)))

    # ── Mock implementations ────────────────────────────────────

    def _mock_rank_highlights(self, *, prompt: str, candidates: list[dict[str, Any]]) -> list[HighlightClip]:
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

    def _mock_generate_packaging(self, *, highlights: list[HighlightClip], prompt: str) -> list[PackagingSuggestion]:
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


# ── Pydantic envelopes ──────────────────────────────────────────

class _HighlightEnvelope(BaseModel):
    highlights: list[HighlightClip]


class _PackagingEnvelope(BaseModel):
    packaging: list[PackagingSuggestion]


# ── Intent detection & mock helpers ─────────────────────────────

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
    if any(kw in lower for kw in ("标题", "题目", "命名", "起名", "取名", "取个名", "给视频", "title", "headline", "name it", "name the")):
        return "title"
    if any(kw in lower for kw in ("字幕", "subtitle", "caption", "台词")):
        return "subtitle"
    if any(kw in lower for kw in ("总结", "摘要", "概要", "summary", "summarize", "概括", "梗概")):
        return "summary"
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
    return (
        "这段内容更集中、更像一句可以独立传播的短视频信息点，适合做高光切片。" if index == 0
        else "这段内容同样具备独立传播潜力。",
        "hook-heavy",
    )


def _build_packaging(*, intent: str, core: str, transcript_hint: str) -> tuple[str, str, list[str], str]:
    """Build packaging suggestion that matches the user's intent."""
    if intent == "title":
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
        "type": "image_url",
        "image_url": {"url": f"data:{media_type};base64,{data}"},
    }


def _mock_chat_response(*, intent: str, has_video: bool) -> str:
    if not has_video:
        return "请先上传一个视频文件，然后告诉我您想做什么，比如「剪3个高光片段」或「给视频起标题」。"
    _MAP = {
        "subtitle": "我可以为您生成视频字幕。稍后我会转写语音并输出 .srt 格式字幕文件，如需继续请发送「生成字幕」。",
        "summary": "我可以为您总结视频内容，提炼核心信息点。如需继续请发送「总结视频」。",
        "highlight": "我可以为您挑选高光片段并剪辑。请发送「剪辑高光」或指定片段数量，如「剪3个15秒片段」。",
        "title": "我可以为您生成标题。请发送「起标题」或「命名视频」。",
        "general": "我是 ClipPilot，您的 AI 视频剪辑助手。我可以帮您：\n• 剪辑高光片段\n• 生成视频标题\n• 制作字幕\n• 总结视频内容\n\n请告诉我您想做什么？",
    }
    return _MAP.get(intent, _MAP["general"])
