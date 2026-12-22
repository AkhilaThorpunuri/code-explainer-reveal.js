from __future__ import annotations

import subprocess
import shutil
from pathlib import Path
from typing import Optional
from code_explainer.tts.audio_utils import get_audio_duration


class VideoCompositor:
    """
    Composes raw video recordings and audio narrations into synchronized MP4 files
    using FFmpeg.
    """

    def __init__(self, ffmpeg_bin: Optional[str] = None):
        self.ffmpeg_cmd = ffmpeg_bin or shutil.which("ffmpeg") or "ffmpeg"

    def mux_video_and_audio(
        self,
        video_path: Path,
        audio_path: Path,
        output_mp4_path: Path,
        target_duration: Optional[float] = None
    ) -> Path:
        """
        Multiplexes the Playwright video capture with the synthesized audio narration.

        Args:
            video_path: Raw video file recorded from Playwright (WebM/MP4)
            audio_path: Concatenated audio narration file (MP3/WAV/AAC)
            output_mp4_path: Destination path for the final MP4
            target_duration: Optional explicit target duration to align to

        Returns:
            Path to the final synchronized MP4 file.
        """
        if not video_path.exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        output_mp4_path.parent.mkdir(parents=True, exist_ok=True)

        audio_dur = get_audio_duration(audio_path)
        video_dur = get_audio_duration(video_path)

        # Standard synchronized muxing command
        # libx264 with yuv420p ensures universal browser and mobile compatibility
        cmd = [
            self.ffmpeg_cmd,
            "-y",
            "-i", str(video_path.resolve()),
            "-i", str(audio_path.resolve()),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "21",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(output_mp4_path.resolve())
        ]

        try:
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True
            )
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(
                f"FFmpeg compositing failed (exit code {exc.returncode}):\n{exc.stderr}"
            ) from exc

        if not output_mp4_path.exists() or output_mp4_path.stat().st_size == 0:
            raise RuntimeError(f"FFmpeg finished but output MP4 is empty or missing: {output_mp4_path}")

        return output_mp4_path
