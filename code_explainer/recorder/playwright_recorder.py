from __future__ import annotations

import time
import socket
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import List, Dict, Any, Optional
from playwright.sync_api import sync_playwright


def get_free_port() -> int:
    """Find an available port on localhost."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


class QuietHTTPHandler(SimpleHTTPRequestHandler):
    """HTTP request handler that suppresses console access logs."""
    def log_message(self, format, *args):
        pass


class LocalPresentationServer:
    """Lightweight background HTTP server to serve the Reveal.js directory."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.port = get_free_port()
        self.server: Optional[ThreadingHTTPServer] = None
        self.thread: Optional[threading.Thread] = None

    def start(self):
        handler = partial(QuietHTTPHandler, directory=str(self.directory))
        self.server = ThreadingHTTPServer(("127.0.0.1", self.port), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        time.sleep(0.1)

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.0)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"


class PlaywrightPresentationRecorder:
    """
    Automates and records the Reveal.js presentation using Playwright Chromium.
    Synchronizes slide and fragment transitions with the provided audio timeline.
    """

    def __init__(
        self,
        width: int = 1920,
        height: int = 1080,
        fps: int = 30
    ):
        self.width = width
        self.height = height
        self.fps = fps

    def record_presentation(
        self,
        html_file: Path,
        timeline: List[Dict[str, Any]],
        output_dir: Path
    ) -> Path:
        """
        Record the presentation video according to the timeline schedule.

        Args:
            html_file: Path to the generated presentation index.html
            timeline: Ordered list of {slideIndex, duration}
            output_dir: Directory where raw video capture will be placed

        Returns:
            Path to the captured raw video file (.webm)
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        server = LocalPresentationServer(html_file.parent)
        server.start()

        target_url = f"{server.url}/{html_file.name}"
        total_duration = sum(item["duration"] for item in timeline)
        timeout_ms = int((total_duration + 15) * 1000)

        recorded_video_path: Optional[Path] = None

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    headless=True,
                    args=[
                        "--disable-web-security",
                        "--allow-file-access-from-files",
                        "--enable-blink-features=ResizeObserver",
                        "--disable-font-subpixel-positioning"
                    ]
                )

                context = browser.new_context(
                    viewport={"width": self.width, "height": self.height},
                    record_video_dir=str(output_dir),
                    record_video_size={"width": self.width, "height": self.height}
                )

                page = context.new_page()
                page.on("pageerror", lambda err: print(f"[Browser Error] {err}"))

                page.goto(target_url, wait_until="networkidle", timeout=30000)

                # Wait for Reveal.js to mount and dispatch ready
                page.wait_for_function(
                    "() => window.__revealReady === true || (window.Reveal && typeof window.Reveal.isReady === 'function' && window.Reveal.isReady())",
                    timeout=20000
                )

                # Execute timeline in browser
                page.evaluate("timeline => window.playTimeline(timeline)", timeline)

                # Wait for playback completion
                page.wait_for_function(
                    "() => window.__presentationFinished === true",
                    timeout=timeout_ms
                )

                # Buffer a short moment for final frame render
                page.wait_for_timeout(400)

                video_ref = page.video
                context.close()
                browser.close()

                if video_ref:
                    raw_path = video_ref.path()
                    recorded_video_path = Path(raw_path)
                else:
                    # Look for newly created webm file in output_dir
                    webm_files = list(output_dir.glob("*.webm"))
                    if webm_files:
                        recorded_video_path = max(webm_files, key=lambda f: f.stat().st_mtime)

        finally:
            server.stop()

        if not recorded_video_path or not recorded_video_path.exists():
            raise RuntimeError("Playwright recording completed but no video file was generated.")

        return recorded_video_path
