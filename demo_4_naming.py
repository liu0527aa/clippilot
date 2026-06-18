"""Demo 4：视频智能命名 agent。

用法：
  python demo_4_naming.py <视频路径> [--prompt "自定义需求"] [--count 5]
  python demo_4_naming.py test_video.mp4
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")


async def main() -> None:
    parser = argparse.ArgumentParser(description="视频智能命名 agent")
    parser.add_argument("video", help="视频文件路径")
    parser.add_argument("--prompt", default="为这个视频生成标题", help="命名需求描述")
    parser.add_argument("--count", type=int, default=5, help="生成标题数量")
    args = parser.parse_args()

    video_path = Path(args.video)
    if not video_path.exists():
        print(f"错误：找不到视频文件 {video_path}", file=sys.stderr)
        sys.exit(1)

    # 延迟导入避免环境问题
    from app.agents.naming.contracts import NamingRequest
    from app.agents.naming.graph import NamingContext, NamingWorkflow
    from app.core.config import get_settings
    from app.infrastructure.llm.llm_client import LLMAssistant
    from app.infrastructure.llm.prompt_loader import PromptLoader
    from app.services.media.probe import MediaProbeService
    from app.services.speech.asr import MockASRService
    from app.services.storage import UploadResolver

    settings = get_settings()

    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    llm = LLMAssistant(
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
        model="bytedance-seed/seed-1.6-flash",
        vision_api_key=api_key,
        vision_base_url="https://openrouter.ai/api/v1",
        vision_model="bytedance-seed/seed-1.6-flash",
        use_mock=not api_key,
        prompt_loader=PromptLoader(),
    )

    context = NamingContext(
        resolver=UploadResolver(settings.upload_dir),
        probe=MediaProbeService(),
        asr=MockASRService(settings.fixture_dir),
        llm=llm,
        export_dir=settings.export_dir,
    )

    workflow = NamingWorkflow(context)
    request = NamingRequest(
        file_path=str(video_path.resolve()),
        prompt=args.prompt,
        count=args.count,
    )

    print(f"视频: {video_path}")
    print(f"需求: {args.prompt}")
    print()

    result = await workflow.run(request=request)

    print(f"=== 生成标题候选（共 {len(result.titles)} 个，内容来源: {result.content_source}）===\n")
    for i, c in enumerate(result.titles, 1):
        print(f"[{i}] {c.title}")
        print(f"    风格：{c.style}  |  {c.rationale}")
        print()


if __name__ == "__main__":
    asyncio.run(main())
