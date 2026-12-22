from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Optional, Callable
from rich.console import Console

from code_explainer.config import get_settings
from code_explainer.models import ExplainerScript, PresentationConfig
from code_explainer.explainer.local_explainer import LocalExplainer
from code_explainer.explainer.gemini_explainer import GeminiExplainer
from code_explainer.explainer.script_loader import load_custom_script
from code_explainer.presentation.generator import PresentationGenerator
from code_explainer.tts.elevenlabs import ElevenLabsClient
from code_explainer.tts.audio_utils import concatenate_audio_segments, create_silence_audio
from code_explainer.recorder.playwright_recorder import PlaywrightPresentationRecorder
from code_explainer.video.compositor import VideoCompositor


console = Console()


class ExplainerPipeline:
    """End-to-end production pipeline transforming source code into an educational video."""

    def __init__(
        self,
        elevenlabs_api_key: Optional[str] = None,
        elevenlabs_voice_id: Optional[str] = None,
        gemini_api_key: Optional[str] = None,
        keep_temp: bool = False,
        offline: bool = False
    ):
        self.settings = get_settings()
        self.elevenlabs_api_key = elevenlabs_api_key or self.settings.get_elevenlabs_api_key()
        self.elevenlabs_voice_id = elevenlabs_voice_id or self.settings.elevenlabs_voice_id
        self.gemini_api_key = gemini_api_key or self.settings.get_gemini_api_key()
        self.keep_temp = keep_temp
        self.offline = offline

    def run(
        self,
        source_file: Optional[Path] = None,
        custom_script: Optional[Path] = None,
        output_path: Optional[Path] = None,
        use_gemini: bool = False,
        target_duration: Optional[float] = None,
        progress_callback: Optional[Callable[[str, int], None]] = None
    ) -> Path:
        """
        Execute the video generation workflow.
        """
        def update_progress(msg: str, step: int):
            if progress_callback:
                progress_callback(msg, step)
            else:
                console.log(f"[bold cyan]Step {step}/5:[/] {msg}")

        # 1. Determine Output Path
        if output_path is None:
            base_name = source_file.stem if source_file else "code_walkthrough"
            output_path = Path(f"{base_name}_explainer.mp4")

        # 2. Build or Load Script
        update_progress("Generating or loading educational script...", 1)
        if custom_script:
            script = load_custom_script(custom_script)
            file_name = source_file.name if source_file else "custom_code"
        else:
            if not source_file or not source_file.exists():
                raise FileNotFoundError(f"Source file not found: {source_file}")
            
            code = source_file.read_text(encoding="utf-8")
            file_name = source_file.name

            if use_gemini and not self.offline:
                explainer = GeminiExplainer(api_key=self.gemini_api_key)
                script = explainer.generate_script(code, file_path=source_file, target_duration=target_duration)
            else:
                explainer = LocalExplainer()
                script = explainer.generate_script(code, file_path=source_file, target_duration=target_duration)

        # 3. Setup temporary workspace
        job_id = uuid.uuid4().hex[:8]
        temp_dir = Path(tempfile.gettempdir()) / f"code_explainer_{job_id}"
        temp_dir.mkdir(parents=True, exist_ok=True)
        audio_dir = temp_dir / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)

        try:
            # 4. Generate Reveal.js Presentation
            update_progress("Building Reveal.js animated presentation deck...", 2)
            pres_gen = PresentationGenerator()
            pres_html_path = temp_dir / "index.html"
            pres_config = PresentationConfig()
            pres_gen.render(
                script=script,
                output_file=pres_html_path,
                config=pres_config,
                file_name=file_name
            )

            # 5. Synthesize Audio for each segment
            update_progress(f"Synthesizing voice narration for {len(script.segments)} segments...", 3)
            segment_audio_files: list[Path] = []
            tts_client = ElevenLabsClient(
                api_key=self.elevenlabs_api_key,
                voice_id=self.elevenlabs_voice_id
            )

            for idx, segment in enumerate(script.segments):
                update_progress(
                    f"Synthesizing voice narration ({idx + 1}/{len(script.segments)}: {segment.title[:35]})...",
                    3
                )
                seg_audio_path = audio_dir / f"segment_{idx:03d}.mp3"
                
                # Check if we should use ElevenLabs or fallback/offline audio
                if self.offline or not self.elevenlabs_api_key:
                    # In offline mode or when API key is omitted, synthesize timed tone/silence
                    word_count = len(segment.narration.split())
                    estimated_dur = max(2.5, min(15.0, word_count / 2.5))
                    create_silence_audio(estimated_dur, seg_audio_path)
                else:
                    tts_client.generate_speech(segment.narration, seg_audio_path)

                segment_audio_files.append(seg_audio_path)

            # Concatenate audio segments and extract synchronized timeline
            combined_audio_path = temp_dir / "narration_full.mp3"
            _, timeline_manifest = concatenate_audio_segments(
                audio_files=segment_audio_files,
                output_file=combined_audio_path,
                pause_between=pres_config.pause_after_segment,
                temp_dir=temp_dir
            )

            # 6. Record presentation in Playwright
            update_progress("Recording presentation animation in headless Playwright Chromium...", 4)
            recorder = PlaywrightPresentationRecorder(
                width=pres_config.width,
                height=pres_config.height
            )
            raw_video_path = recorder.record_presentation(
                html_file=pres_html_path,
                timeline=timeline_manifest,
                output_dir=temp_dir / "recordings"
            )

            # 7. Multiplex Video & Audio with FFmpeg
            update_progress("Compositing synchronized MP4 video with FFmpeg...", 5)
            compositor = VideoCompositor()
            final_video = compositor.mux_video_and_audio(
                video_path=raw_video_path,
                audio_path=combined_audio_path,
                output_mp4_path=output_path,
                target_duration=target_duration
            )

            return final_video

        finally:
            if not self.keep_temp and temp_dir.exists():
                try:
                    shutil.rmtree(temp_dir, ignore_errors=True)
                except Exception:
                    pass
