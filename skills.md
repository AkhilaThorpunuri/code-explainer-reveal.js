---
name: code-to-video-explainer
description: Complete blueprint and reference guide for converting source code files into synchronized educational videos using Reveal.js, ElevenLabs TTS, Playwright, and FFmpeg.
---

# Code-to-Video Explainer Skill

This skill documents the end-to-end architecture, technical implementation, and critical edge-case solutions for building an automated CLI that converts source-code files into complete, synchronized educational videos.

---

## 1. System Architecture

The pipeline consists of 5 modular stages:

```
[Source Code / Custom Script]
          │
          ▼
1. Explainer Engine
   ├── Local AST Chunker (Offline, groups imports, functions, loops, returns)
   ├── Optional Google Gemini API (Pedagogical beginner scripts)
   └── Custom Script Loader (JSON / YAML manual override)
          │
          ▼
2. Presentation Builder (Reveal.js)
   ├── Clean Light Theme with macOS window controls
   ├── Highlight.js syntax highlighting
   ├── Dynamic Auto-Centering for long code files
   └── Timeline controller (player.js)
          │
          ├───► 3. Voice Synthesizer (ElevenLabs TTS)
          │        ├── Per-segment MP3 synthesis with retry backoff
          │        ├── Millisecond duration probing (ffprobe)
          │        └── Audio stitching with natural pauses (0.5s)
          ▼
4. Headless Browser Recorder (Playwright)
   ├── Local HTTP server (avoids file URI / CORS issues)
   ├── 1080p viewport (1920x1080)
   └── Timeline execution (locks slide duration to audio duration)
          │
          ▼
5. Compositor (FFmpeg)
   ├── Multiplexes recorded video (.webm) and stitched audio (.mp3)
   └── High-definition H.264 / AAC MP4 with +faststart
```

---

## 2. Hard-Earned Gotchas & Critical Fixes

These solutions solve non-obvious failure modes discovered during real-world execution:

### A. Code Window Auto-Centering in Long Files
* **Problem**: When a source code file is long (e.g. 50–100+ lines), the rendered code is 2,000–3,500px tall. The slide's `.code-content` container has `max-height: 520px; overflow-y: auto`. When Reveal advances to a highlighted line at line 55, the container stays scrolled at `scrollTop: 0`. The viewer sees only lines 1–16 on every slide, making the video appear completely frozen.
* **Fix**: Implement `scrollToActiveHighlight()` in `player.js`:
  ```javascript
  function scrollToActiveHighlight() {
      const slide = window.Reveal ? window.Reveal.getCurrentSlide() : null;
      if (!slide) return;
      const codeBox = slide.querySelector('.code-content');
      if (!codeBox) return;

      const allHl = slide.querySelectorAll('table tr.highlight-line, .highlight-line');
      if (allHl && allHl.length > 0) {
          const firstHl = allHl[0];
          const lastHl = allHl[allHl.length - 1];
          const hlTop = firstHl.offsetTop;
          const hlBottom = lastHl.offsetTop + lastHl.clientHeight;
          const hlHeight = hlBottom - hlTop;
          const boxHeight = codeBox.clientHeight;
          // Center the highlighted range in the viewport
          const targetScroll = Math.max(0, hlTop - (boxHeight / 2) + (hlHeight / 2));
          codeBox.scrollTop = targetScroll;
      }
  }
  ```
  Hook this function to `slidechanged`, `ready`, and within `playTimeline` after each step.

### B. High-Contrast Code Line Spotlight
* **Problem**: Default Reveal highlight CSS uses `rgba(37, 99, 235, 0.08)`, which is barely visible on white themes.
* **Fix**: Apply a prominent, accessible spotlight:
  ```css
  /* Dim non-highlighted lines */
  .reveal pre code.has-line-highlights tr:not(.highlight-line) {
      opacity: 0.25 !important;
      filter: blur(0.2px);
      transition: opacity 0.25s ease;
  }
  /* Spotlight highlighted lines */
  .reveal pre code.has-line-highlights tr.highlight-line {
      background: #e0e7ff !important; /* Soft indigo */
      border-left: 6px solid #2563eb !important; /* Strong blue accent */
      font-weight: 600 !important;
      opacity: 1 !important;
      filter: none !important;
  }
  .reveal pre code.has-line-highlights tr.highlight-line td {
      color: #0f172a !important;
  }
  ```

### C. Jinja2 Autoescape Bug with Embedded JS/CSS
* **Problem**: In Jinja2, using `autoescape=True` escapes `<` to `&lt;` and `&` to `&amp;` inside `<script>` and `<style>` blocks. This causes syntax errors in JavaScript (e.g., `for (let i = 0; i &lt; n; i++)`).
* **Fix**: Always mark inlined scripts and styles as safe:
  ```html
  <style>{{ styles_css | safe }}</style>
  <script>{{ player_js | safe }}</script>
  ```

### D. Windows Console UnicodeEncodeError (`charmap` codec)
* **Problem**: Python on Windows PowerShell often uses `cp1252` encoding. Libraries like `rich` using `SpinnerColumn()` emit Unicode Braille characters (`\u2838`) that crash with `UnicodeEncodeError`.
* **Fix**: Reconfigure stdout and use ASCII-safe indicators:
  ```python
  if sys.platform == "win32":
      try:
          if hasattr(sys.stdout, "reconfigure"):
              sys.stdout.reconfigure(encoding="utf-8", errors="replace")
          if hasattr(sys.stderr, "reconfigure"):
              sys.stderr.reconfigure(encoding="utf-8", errors="replace")
      except Exception:
          pass

  # In rich.progress:
  Progress(
      TextColumn("[cyan]•[/cyan] [progress.description]{task.description}"),
      BarColumn(),
      TimeElapsedColumn(),
      console=Console(legacy_windows=False)
  )
  ```

### E. ElevenLabs Network Disconnects & Rate Limits
* **Problem**: Synthesizing 10+ segments sequentially over HTTP can trigger remote connection resets (`Server disconnected without sending a response`) or HTTP 429 rate limits.
* **Fix**: Wrap HTTP calls in an exponential backoff retry loop with explicit timeouts:
  ```python
  timeout = httpx.Timeout(60.0, connect=15.0, read=45.0, write=15.0)
  for attempt in range(1, max_retries + 1):
      try:
          with httpx.Client(timeout=timeout) as client:
              response = client.post(url, json=payload, headers=headers)
              if response.status_code == 429:
                  time.sleep(float(response.headers.get("Retry-After", 2.0 * attempt)))
                  continue
              if response.status_code >= 500:
                  time.sleep(2.0 * attempt)
                  continue
              # Write response bytes
              return output_file
      except (httpx.RequestError, httpx.HTTPError) as exc:
          if attempt < max_retries:
              time.sleep(2.0 * attempt)
              continue
          raise ConnectionError(f"TTS failed after {max_retries} attempts: {exc}") from exc
  ```

### F. Grouping Consecutive Imports in AST
* **Problem**: Parsing Python AST creates separate nodes for each `import` and `from ... import ...`. Without grouping, the presentation creates 7–10 repetitive slides just introducing imports.
* **Fix**: Accumulate consecutive import nodes into a single block that highlights the entire import section (e.g. `lines 14-25`).

---

## 3. Data Schema & Models

```python
class CodeSegment(BaseModel):
    id: str                       # e.g., 'seg_1'
    title: str                    # Human-readable step title
    narration: str                # Spoken script for this step
    highlight_lines: Optional[str]# e.g., '14-25' or '51'
    code_override: Optional[str]  # Custom snippet override
    slide_type: Literal["title", "code", "summary"] = "code"
    duration_seconds: Optional[float] = None
    execution_flow: Optional[str] = None  # e.g. 'Main Entry -> binary_search()'
    active_scope: Optional[str] = None    # e.g. 'binary_search' or '__main__'
    flow_step: Optional[str] = None       # e.g. 'Function Call', 'Loop Evaluation'


class ExplainerScript(BaseModel):
    title: str
    description: Optional[str] = ""
    language: str = "python"
    full_code: str
    segments: List[CodeSegment]
    target_duration: Optional[float] = None
```

---

## 4. Reusable Custom Script Format

Users can override AI/AST generation by supplying an editable JSON or YAML script:

```json
{
  "title": "Understanding Binary Search",
  "language": "python",
  "full_code": "def binary_search(arr, target):\n    ...",
  "segments": [
    {
      "id": "seg_0",
      "title": "Introduction",
      "narration": "Welcome to this walkthrough of binary search.",
      "highlight_lines": null,
      "slide_type": "title"
    },
    {
      "id": "seg_1",
      "title": "Pointer Initialization",
      "narration": "Lines 6 and 7 initialize our search range boundaries.",
      "highlight_lines": "6-7",
      "slide_type": "code"
    },
    {
      "id": "seg_summary",
      "title": "Recap",
      "narration": "Binary search halves the search space in logarithmic time.",
      "highlight_lines": null,
      "slide_type": "summary"
    }
  ]
}
```

---

## 5. Standard CLI Commands

```powershell
# 1. Full production video generation with ElevenLabs voiceover
python -m code_explainer.cli generate samples/my_file.py -o my_video.mp4

# 2. With Google Gemini AI-generated explanations
python -m code_explainer.cli generate samples/my_file.py --use-gemini -o ai_video.mp4

# 3. Offline test mode (synthesizes audio tones, no external API calls)
python -m code_explainer.cli generate samples/my_file.py --offline -o test.mp4

# 4. Scaffold an editable custom script template from code
python -m code_explainer.cli init-script samples/my_file.py -o my_script.json

# 5. Render video from a customized script
python -m code_explainer.cli generate --script my_script.json -o custom_video.mp4
```

---

## 6. How to Extend / Modify This System

1. **Changing TTS Provider**:
   - Replace or subclass `ElevenLabsClient` with Edge-TTS (free offline), OpenAI TTS, or Amazon Polly.
   - Requirement: Return an audio file and measure duration via `get_audio_duration()`.
2. **Customizing Presentation Styling**:
   - Edit [styles.css](file:///c:/Code/code-explainer/code_explainer/presentation/templates/styles.css) to change fonts, colors, or code window chrome.
3. **Pacing & Duration Adjustment**:
   - Pass `--target-duration <seconds>` to guide script length (~140 words/minute) and slide pause buffers.
