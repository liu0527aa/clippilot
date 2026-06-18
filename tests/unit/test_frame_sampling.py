import shutil
import subprocess
from pathlib import Path

from app.agents.contracts import CandidateSegment, UploadAsset
from app.services.vision.frame_filter import FrameSamplingService


def test_frame_sampling_outputs_images(tmp_path: Path) -> None:
    ffmpeg_bin = shutil.which('ffmpeg')
    assert ffmpeg_bin is not None
    video_path = tmp_path / 'frame-demo.mp4'
    command = [
        ffmpeg_bin,
        '-y',
        '-f', 'lavfi',
        '-i', 'color=c=0x111827:s=720x1280:d=4:r=30',
        '-c:v', 'libx264',
        '-pix_fmt', 'yuv420p',
        str(video_path),
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr

    asset = UploadAsset(
        file_id='beefcafe',
        filename='frame-demo.mp4',
        path=str(video_path),
        duration_seconds=4.0,
        fps=30.0,
        width=720,
        height=1280,
        has_audio=False,
        is_vertical=True,
    )
    sampler = FrameSamplingService(tmp_path)
    cues = sampler.sample(
        job_id='job-1',
        source_asset=asset,
        candidate_segments=[
            CandidateSegment(
                segment_id='segment-1',
                start_seconds=0.0,
                end_seconds=2.0,
                transcript_summary='demo',
            )
        ],
    )
    assert cues
    for path in cues[0].keyframe_paths:
        file_path = Path(path)
        assert file_path.exists()
        assert file_path.suffix == '.png'
