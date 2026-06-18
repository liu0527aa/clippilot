"""Demo 3：多模态 — 从真实视频抽帧，让 VLM 给出剪辑建议。

流程：
1. 用 ffmpeg testsrc 生成一段带运动画面的测试视频（无需网络/外部素材）
2. 用 cv2 每秒抽一帧
3. 把帧编码为 base64 data-URL，发给 OpenRouter 视觉模型
4. 打印每帧的 JSON 剪辑建议
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path

import cv2

from openrouter_client import get_client, VISION_MODEL

VIDEO_PATH = Path("test_video.mp4")
FRAMES_DIR = Path("test_frames")
DURATION_SEC = 5
FPS = 1  # 每秒抽 1 帧，共 5 帧


def make_test_video(path: Path, duration: int = DURATION_SEC) -> None:
    """用 ffmpeg 生成一段彩色测试视频（smptebars + 运动字幕）。"""
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", "smptebars=size=640x360:rate=25",
        "-t", str(duration),
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("ffmpeg stderr:", result.stderr[-500:], file=sys.stderr)
        raise RuntimeError("ffmpeg failed to generate test video")
    print(f"已生成测试视频: {path}  ({duration}s)")


def extract_frames(video_path: Path, out_dir: Path, fps: int = FPS) -> list[Path]:
    """用 cv2 按指定帧率抽帧，返回抽出的帧路径列表。"""
    out_dir.mkdir(exist_ok=True)
    cap = cv2.VideoCapture(str(video_path))
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 25
    interval = max(1, int(src_fps / fps))

    frame_paths: list[Path] = []
    idx = 0
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        if idx % interval == 0:
            p = out_dir / f"frame_{idx:04d}.jpg"
            cv2.imwrite(str(p), frame)
            frame_paths.append(p)
        idx += 1
    cap.release()
    print(f"抽取帧数: {len(frame_paths)}  → {out_dir}/")
    return frame_paths


def to_data_url(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode()
    return f"data:image/jpeg;base64,{b64}"


def analyse_frame(client, frame_path: Path, frame_no: int) -> dict:
    resp = client.chat.completions.create(
        model=VISION_MODEL,
        messages=[
            {
                "role": "system",
                "content": "你是一个视频剪辑助手，擅长基于画面内容判断镜头价值。",
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"这是视频第 {frame_no} 帧。请用 JSON 输出（不要 markdown 代码块）："
                            '{ "scene": "简述画面内容", "keep": true或false, "reason": "理由" }'
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": to_data_url(frame_path)},
                    },
                ],
            },
        ],
        max_tokens=300,
    )
    raw = resp.choices[0].message.content.strip()
    # 去掉可能的 markdown 代码块包装
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw": raw}


def main() -> None:
    # 1. 生成测试视频
    if not VIDEO_PATH.exists():
        make_test_video(VIDEO_PATH)
    else:
        print(f"复用已有测试视频: {VIDEO_PATH}")

    # 2. 抽帧
    frames = extract_frames(VIDEO_PATH, FRAMES_DIR)
    if not frames:
        print("未能抽取任何帧，请检查 ffmpeg 和 cv2 安装。", file=sys.stderr)
        sys.exit(1)

    # 3. 调用 VLM
    client = get_client()
    print(f"\n=== 使用模型: {VISION_MODEL} ===\n")

    results = []
    for i, fp in enumerate(frames, 1):
        print(f"[{i}/{len(frames)}] 分析 {fp.name} ...")
        result = analyse_frame(client, fp, frame_no=i)
        results.append({"frame": fp.name, **result})
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print()

    keep_count = sum(1 for r in results if r.get("keep") is True)
    print(f"=== 汇总：共 {len(results)} 帧，建议保留 {keep_count} 帧 ===")


if __name__ == "__main__":
    main()
