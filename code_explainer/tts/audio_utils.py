from __future__ import annotations

import subprocess
import shutil
from pathlib import Path
from typing import List, Tuple, Dict, Any


def get_audio_duration(audio_file: Path) -> float:
    """
    Get exact duration of an audio file in seconds using ffprobe.
    """
    if not audio_file.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_file}")

    ffprobe_cmd = shutil.which("ffprobe")
    if not ffprobe_cmd:
        # Fallback approximation: ~150 words per minute if reading metadata fails
        return 3.0

    try:
        cmd = [
            ffprobe_cmd,
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_file.resolve())
        ]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        return float(result.stdout.strip())
    except Exception:
        return 3.0


def create_silence_audio(duration: float, output_file: Path) -> Path:
    """
    Generate a silent MP3 file of specified duration using ffmpeg.
    """
    ffmpeg_cmd = shutil.which("ffmpeg") or "ffmpeg"
    cmd = [
        ffmpeg_cmd,
        "-y",
        "-f", "lavfi",
        "-i", "anullsrc=r=44100:cl=stereo",
        "-t", f"{duration:.3f}",
        "-q:a", "9",
        "-acodec", "libmp3lame",
        str(output_file.resolve())
    ]
    subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    return output_file


def concatenate_audio_segments(
    audio_files: List[Path],
    output_file: Path,
    pause_between: float = 0.5,
    temp_dir: Optional[Path] = None
) -> Tuple[Path, List[Dict[str, Any]]]:
    """
    Concatenate audio segment files with a subtle pause between them.
    Returns:
        (concatenated_audio_path, timeline_manifest)
    """
    if not audio_files:
        raise ValueError("No audio files provided for concatenation.")

    work_dir = temp_dir or output_file.parent
    work_dir.mkdir(parents=True, exist_ok=True)

    timeline_manifest: List[Dict[str, Any]] = []
    concat_list_file = work_dir / "concat_audio_list.txt"

    # Create silence separator if pause > 0
    silence_file: Optional[Path] = None
    if pause_between > 0:
        silence_file = work_dir / "silence.mp3"
        create_silence_audio(pause_between, silence_file)

    current_timestamp = 0.0
    concat_entries: List[str] = []

    for idx, audio_path in enumerate(audio_files):
        duration = get_audio_duration(audio_path)
        total_segment_duration = duration + (pause_between if idx < len(audio_files) - 1 else 0.2)

        timeline_manifest.append({
            "slideIndex": idx,
            "startTime": current_timestamp,
            "duration": total_segment_duration,
            "audioDuration": duration,
            "pauseDuration": pause_between
        })

        concat_entries.append(f"file '{audio_path.resolve().as_posix()}'")
        if silence_file and idx < len(audio_files) - 1:
            concat_entries.append(f"file '{silence_file.resolve().as_posix()}'")

        current_timestamp += total_segment_duration

    concat_list_file.write_text("\n".join(concat_entries), encoding="utf-8")

    ffmpeg_cmd = shutil.which("ffmpeg") or "ffmpeg"
    cmd = [
        ffmpeg_cmd,
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_list_file.resolve()),
        "-c:a", "libmp3lame",
        "-q:a", "2",
        str(output_file.resolve())
    ]
    subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)

    return output_file, timeline_manifest
