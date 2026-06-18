import shutil
import subprocess
from pathlib import Path

from app.core.errors import MediaToolError
from app.services.media.probe import MediaProbeService


def test_media_probe_reads_real_video_metadata(tmp_path: Path) -> None:
    ffmpeg_bin = shutil.which('ffmpeg')
    assert ffmpeg_bin is not None
    video_path = tmp_path / 'probe-demo.mp4'
    command = [
        ffmpeg_bin,
        '-y',
        '-f', 'lavfi',
        '-i', 'color=c=0x0f172a:s=720x1280:d=3:r=24',
        '-f', 'lavfi',
        '-i', 'sine=frequency=550:sample_rate=44100:d=3',
        '-c:v', 'libx264',
        '-pix_fmt', 'yuv420p',
        '-c:a', 'aac',
        '-shortest',
        str(video_path),
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr

    service = MediaProbeService()
    asset = service.inspect(file_id='deadbeef', path=video_path)
    assert asset.duration_seconds > 0
    assert asset.width == 720
    assert asset.height == 1280
    assert asset.has_audio is True


def test_media_probe_rejects_non_video_file(tmp_path: Path) -> None:
    text_path = tmp_path / 'not-video.mp4'
    text_path.write_text('not really a video', encoding='utf-8')
    service = MediaProbeService()
    try:
        service.inspect(file_id='deadbeef', path=text_path)
    except MediaToolError:
        return
    raise AssertionError('Expected MediaToolError for invalid video file')
