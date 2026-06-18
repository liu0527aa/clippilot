#!/usr/bin/env python3
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings


def seed_demo_assets() -> None:
    settings = get_settings()

    demo_video_path = settings.demo_video_dir / 'demo_product_pitch.mp4'
    if not demo_video_path.exists() or demo_video_path.stat().st_size < 1024:
        _generate_demo_video(demo_video_path)

    upload_path = settings.upload_dir / 'beefcafe__demo_product_pitch.mp4'
    shutil.copyfile(demo_video_path, upload_path)

    print(f'Seeded demo video asset at {demo_video_path}')
    print(f'Seeded demo upload at {upload_path}')


def _generate_demo_video(path: Path) -> None:
    ffmpeg_bin = shutil.which('ffmpeg')
    if ffmpeg_bin is None:
        raise RuntimeError('ffmpeg is required to generate the demo video asset')
    path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg_bin,
        '-y',
        '-f', 'lavfi',
        '-i', 'color=c=0x1f2a44:s=720x1280:d=12:r=30',
        '-f', 'lavfi',
        '-i', 'sine=frequency=440:sample_rate=44100:d=12',
        '-vf', 'drawbox=x=90:y=140:w=540:h=1000:color=0x4cc9f0@0.25:t=fill,drawbox=x=140:y=320:w=440:h=260:color=0xff006e@0.4:t=fill',
        '-c:v', 'libx264',
        '-pix_fmt', 'yuv420p',
        '-c:a', 'aac',
        '-shortest',
        '-movflags', '+faststart',
        str(path),
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr.strip() or 'failed to generate demo video')


if __name__ == '__main__':
    seed_demo_assets()
