# Code Explainer

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Code Explainer** is a Python CLI tool that turns any source-code file into a synchronized, 1080p educational walkthrough video.

It analyzes your code, builds a step-by-step pedagogical script (complete with objectives, Mermaid.js flow diagrams, and execution-flow tracing), renders an animated [Reveal.js](https://revealjs.com/) presentation with a modern dark theme, synthesizes natural voiceover narration with [ElevenLabs](https://elevenlabs.io/), records the presentation in headless Chromium via [Playwright](https://playwright.dev/), and muxes audio and video into a polished MP4 using [FFmpeg](https://ffmpeg.org/).

---

## 🌟 Key Features

- **Multi-Language Support**: Full AST-based execution-flow analysis for Python, plus intelligent block-based chunking for JavaScript, TypeScript, Go, Rust, Java, C/C++, C#, Ruby, PHP, Bash, HTML, CSS, JSON, and YAML.
- **Pedagogical Script Engines**:
  - **Local AST Analyzer (Default & Offline)**: Privacy-safe, zero-API-key analyzer that parses Python ASTs, detects comparisons/benchmarks, traces runtime execution flow and call graphs, and builds beginner-friendly explanations.
  - **Optional Google Gemini AI (`--use-gemini`)**: Powered by Google Gemini (`gemini-2.5-flash` by default, zero OpenAI dependencies) for rich, conversational narration.
  - **Custom Scripts (`--script`)**: Export and edit scripts in JSON or YAML for complete manual control over every slide, diagram, line highlight, and spoken sentence.
- **Rich 5-Stage Animated Reveal.js Presentation**:
  - **Modern Dark Aurora Theme**: High-contrast dark UI (`Inter` & `Fira Code` typography, `atom-one-dark` syntax highlighting, macOS-style code window).
  - **Title Slide**: Dynamic execution roadmap preview and file metadata badges.
  - **Objective Slide**: Mission statement and structured learning goals (`key_points`).
  - **Architecture Diagram Slide**: Auto-generated [Mermaid.js](https://mermaid.js.org/) flowcharts visualizing function calls, data flow, and comparisons.
  - **Interactive Code Slides**: Live **Execution Flow HUD** (execution breadcrumb, active scope badge, flow step tag), progressive syntax-highlighted line ranges, and narration callout.
  - **Summary Slide**: Key takeaways and comparative analysis recaps.
- **Natural Voiceover (ElevenLabs) + Offline Mode**:
  - Per-segment MP3 synthesis via ElevenLabs with automatic retry handling and millisecond-accurate duration probing (`ffprobe`) to eliminate audio-visual drift.
  - Built-in `--offline` mode generates timed audio locally so you can test the entire video pipeline without any API keys.
- **Headless 1080p Recording & Lossless Muxing**:
  - Playwright Chromium records at 1920×1080 (16:9) driven by a synchronized JavaScript timeline (`player.js`).
  - FFmpeg stitches audio with natural pauses and produces a web-ready H.264/AAC MP4 (`+faststart`).
- **Pacing & Duration Controls**:
  - Use `--target-duration` to guide narration pacing and video timing.
- **Secure by Default**:
  - API keys are loaded from `.env` or environment variables via Pydantic `SecretStr` and are never logged.

---

## 🏗️ How It Works (Architecture)

```text
                       ┌────────────────────────────────────────┐
                       │           Source Code Input            │
                       └───────────────────┬────────────────────┘
                                           │
                 ┌─────────────────────────┴─────────────────────────┐
                 ▼                                                   ▼
 ┌───────────────────────────────┐                   ┌───────────────────────────────┐
 │ Option A: Custom Script       │                   │ Option B: Explainer Engine    │
 │ (JSON / YAML provided by user)│                   │ - Local AST Flow Analyzer     │
 └───────────────┬───────────────┘                   │ - Optional Google Gemini API  │
                 │                                   └───────────────┬───────────────┘
                 └─────────────────────────┬─────────────────────────┘
                                           ▼
                           ┌───────────────────────────────┐
                           │  Structured Script & Segments │
                           │ (Title, Objective, Diagram,   │
                           │  Code Steps, Summary)         │
                           └───────────────┬───────────────┘
                 ┌─────────────────────────┴─────────────────────────┐
                 ▼                                                   ▼
 ┌───────────────────────────────┐                   ┌───────────────────────────────┐
 │ ElevenLabs TTS / Offline Audio│                   │ Reveal.js Deck Builder        │
 │ - Per-segment MP3 synthesis   │                   │ - Dark aurora theme + HUD     │
 │ - Exact ffprobe durations     │                   │ - Mermaid.js flowcharts       │
 │ - Concatenated timeline       │                   │ - Progressive line highlights │
 └───────────────┬───────────────┘                   └───────────────┬───────────────┘
                 │                                                   │
                 │             ┌─────────────────────────────────────┘
                 │             ▼
                 │  ┌────────────────────────────────────┐
                 │  │ Playwright Headless Recorder       │
                 │  │ - 1920x1080 16:9 Chromium viewport │
                 │  │ - Synced slide transitions         │
                 │  └──────────────────┬─────────────────┘
                 │                     │
                 ▼                     ▼
 ┌───────────────────────────────────────────────────────────────┐
 │                      FFmpeg Compositor                        │
 │  - Drift-free audio/video muxing                              │
 │  - H.264 / AAC MP4 output (+faststart)                        │
 └───────────────────────────────┬───────────────────────────────┘
                                 ▼
                 ┌───────────────────────────────┐
                 │   Final Educational MP4       │
                 └───────────────────────────────┘
```

---

## 📋 Prerequisites

1. **Python 3.10+**
2. **FFmpeg** (including `ffprobe`) installed and available on your system `PATH`:
   - **Windows**: `winget install Gyan.FFmpeg` or `choco install ffmpeg`
   - **macOS**: `brew install ffmpeg`
   - **Linux (Debian/Ubuntu)**: `sudo apt-get install ffmpeg`

---

## 🚀 Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/AkhilaThorpunuri/code-explainer-reveal.js.git
   cd code-explainer-reveal.js
   ```

2. **Install the package**:
   ```bash
   # Core installation (Local AST explainer + ElevenLabs TTS + Playwright + FFmpeg)
   pip install -e .

   # Optional: include Google Gemini AI script generation
   pip install -e ".[gemini]"

   # Optional: include dev/testing dependencies (pytest)
   pip install -e ".[dev]"
   ```

3. **Install Playwright's Chromium browser**:
   ```bash
   playwright install chromium
   ```

---

## 🔑 Environment Configuration

Copy `.env.example` to `.env` (never commit `.env` to git):

```bash
cp .env.example .env
```

Configure your keys and defaults in `.env`:

```dotenv
# ElevenLabs API Key (Required for voiceover synthesis unless using --offline)
ELEVENLABS_API_KEY=your_elevenlabs_api_key_here

# ElevenLabs Voice ID (Optional - defaults to '21m00Tcm4TlvDq8ikWAM' - Rachel)
# Other popular voices:
#   pNInz6obpgDQGcFmaJgB (Adam - deep, authoritative)
#   EXAVITQu4vr4xnSDxMaL (Bella - engaging, bright)
ELEVENLABS_VOICE_ID=21m00Tcm4TlvDq8ikWAM

# ElevenLabs Model ID (Optional - defaults to 'eleven_multilingual_v2')
ELEVENLABS_MODEL_ID=eleven_multilingual_v2

# Google Gemini API Key (Optional - required only when using --use-gemini)
GEMINI_API_KEY=

# Google Gemini Model (Optional - defaults to 'gemini-2.5-flash')
GEMINI_MODEL=gemini-2.5-flash

# Video Defaults (Optional)
DEFAULT_VIDEO_WIDTH=1920
DEFAULT_VIDEO_HEIGHT=1080
DEFAULT_FPS=30
```

---

## 💻 Usage & CLI Reference

Check that the CLI is installed:

```bash
code-explainer --version
```

### Quick Start Examples

**1. Generate a video with the default Local AST Explainer + ElevenLabs TTS:**
```bash
code-explainer generate samples/binary_search.py -o binary_search.mp4
```

**2. Test completely offline (no API keys required):**
```bash
code-explainer generate samples/binary_search.py --offline -o offline_demo.mp4
```

**3. Use Google Gemini AI for script generation:**
```bash
code-explainer generate samples/llm_vs_agent.py --use-gemini -o llm_vs_agent.mp4
```

**4. Set a target video duration (in seconds):**
```bash
code-explainer generate samples/binary_search.py --target-duration 45 -o quick_search.mp4
```

**5. Override Voice ID, API keys, or keep intermediate artifacts:**
```bash
code-explainer generate samples/binary_search.py \
  --voice-id pNInz6obpgDQGcFmaJgB \
  --api-key YOUR_ELEVENLABS_KEY \
  --keep-temp \
  -o custom_voice.mp4
```

### All `generate` Options

| Option | Short | Description |
| --- | --- | --- |
| `SOURCE_FILE` | — | Path to the source-code file to explain (optional if `--script` is provided). |
| `--output PATH` | `-o` | Destination path for the final MP4 video (defaults to `<stem>_explainer.mp4`). |
| `--script PATH` | `-s` | Path to a custom JSON or YAML explanation script. |
| `--use-gemini` | — | Use Google Gemini API to generate the script (requires `GEMINI_API_KEY` and `google-genai`). |
| `--target-duration FLOAT` | `-d` | Target video duration in seconds (guides script pacing and slide timing). |
| `--voice-id TEXT` | — | ElevenLabs Voice ID (overrides `ELEVENLABS_VOICE_ID`). |
| `--api-key TEXT` | — | ElevenLabs API Key (overrides `ELEVENLABS_API_KEY`). |
| `--gemini-api-key TEXT` | — | Google Gemini API Key (overrides `GEMINI_API_KEY`). |
| `--offline` | — | Run completely offline with Local AST analysis and synthesized audio (no API calls). |
| `--keep-temp` | — | Keep intermediate HTML slides, MP3 segments, and raw recordings in the temp directory. |

### Custom Scripts (`init-script` + `generate --script`)

For full control over slide titles, narration text, Mermaid diagrams, and highlighted lines:

**Step 1 — Scaffold an editable JSON or YAML script from any source file:**
```bash
code-explainer init-script samples/binary_search.py -o my_script.json
# Or YAML:
code-explainer init-script samples/binary_search.py -o my_script.yaml
```

**Step 2 — Edit `my_script.json` to customize segments:**
Supported `slide_type` values are `"title"`, `"objective"`, `"diagram"`, `"code"`, and `"summary"`.

```json
{
  "title": "Deep Dive: Binary Search",
  "description": "A step-by-step execution walkthrough of binary search.",
  "language": "python",
  "full_code": "def binary_search(arr, target):\n    ...",
  "segments": [
    {
      "id": "seg_0",
      "title": "Deep Dive: Binary Search",
      "narration": "In this video we discover how binary search finds values in logarithmic time.",
      "slide_type": "title"
    },
    {
      "id": "seg_obj",
      "title": "Problem Scope & Objectives",
      "narration": "We will trace how binary search narrows the search space in half each iteration.",
      "slide_type": "objective",
      "key_points": [
        "Initialize left and right boundary pointers",
        "Compute the midpoint and compare with the target",
        "Eliminate half of the remaining elements on each step"
      ]
    },
    {
      "id": "seg_diag",
      "title": "Execution Flow Diagram",
      "narration": "Here is how control flows from initialization through the search loop.",
      "slide_type": "diagram",
      "diagram_code": "flowchart TD\n    A[Start] --> B[Compute Mid]\n    B --> C{Match?}\n    C -->|Yes| D[Return Index]\n    C -->|No| B"
    },
    {
      "id": "seg_1",
      "title": "Initialize Pointers",
      "narration": "Lines 6 and 7 initialize our search range boundaries.",
      "highlight_lines": "6-7",
      "slide_type": "code",
      "execution_flow": "Main Entry -> binary_search()",
      "active_scope": "binary_search",
      "flow_step": "Initialization"
    },
    {
      "id": "seg_summary",
      "title": "Key Takeaways",
      "narration": "Binary search runs in O(log n) time by halving the search interval on every check.",
      "slide_type": "summary"
    }
  ]
}
```

**Step 3 — Render the video from your custom script:**
```bash
code-explainer generate --script my_script.json -o custom_walkthrough.mp4
```

---

## 📁 Repository Structure

```text
code-explainer/
├── .env.example                     # Environment variables template
├── .gitignore                       # Git ignore rules (.env, scratch/, *.mp4, etc.)
├── README.md                        # Project documentation
├── pyproject.toml                   # Package metadata, dependencies & CLI entry point
├── code_explainer/
│   ├── __init__.py                  # Package version
│   ├── cli.py                       # Typer CLI commands (generate, init-script)
│   ├── config.py                    # Pydantic settings & secret management
│   ├── models.py                    # Data models (CodeSegment, ExplainerScript, PresentationConfig)
│   ├── pipeline.py                  # End-to-end 5-stage orchestration pipeline
│   ├── explainer/
│   │   ├── base.py                  # BaseExplainer interface
│   │   ├── local_explainer.py       # Python AST flow analyzer & generic block chunker
│   │   ├── gemini_explainer.py      # Optional Google Gemini explainer
│   │   └── script_loader.py         # JSON/YAML script loader & template generator
│   ├── presentation/
│   │   ├── generator.py             # Reveal.js HTML presentation builder
│   │   └── templates/
│   │       ├── index.html.jinja2    # Reveal.js dark aurora theme & Mermaid template
│   │       ├── styles.css           # Modern dark UI, HUD & macOS code window styles
│   │       └── player.js            # Synchronized browser playback controller
│   ├── tts/
│   │   ├── elevenlabs.py            # ElevenLabs TTS API client with retries
│   │   └── audio_utils.py           # ffprobe duration extraction, silence gen & concatenation
│   ├── recorder/
│   │   └── playwright_recorder.py   # Headless Chromium automation & 1080p screen recording
│   └── video/
│       └── compositor.py            # FFmpeg audio/video muxing
├── samples/
│   ├── binary_search.py             # Sample Python algorithm
│   ├── fibonacci.js                 # Sample JavaScript file
│   ├── components-of-agents.py      # Sample AI agent components walkthrough
│   ├── llm_vs_agent.py              # Sample LLM vs Agent comparative walkthrough
│   ├── 4_2_aents_in_sequence.py     # Sample sequential multi-agent workflow
│   ├── custom_script.json           # Example custom JSON script
│   ├── custom_script.yaml           # Example custom YAML script
│   └── llm_vs_agent_script.json     # Example comparative custom JSON script
└── tests/
    ├── conftest.py                  # Shared pytest fixtures
    ├── test_cli.py                  # CLI command tests
    ├── test_compositor.py           # FFmpeg compositing tests
    ├── test_config.py               # Settings & secret masking tests
    ├── test_gemini_explainer.py     # Gemini explainer tests (mocked)
    ├── test_local_explainer.py      # AST, execution-flow & Mermaid diagram tests
    ├── test_models.py               # Pydantic data model tests
    ├── test_presentation.py         # Reveal.js HTML & HUD rendering tests
    └── test_tts.py                  # ElevenLabs TTS, retry & audio concatenation tests
```

---

## 🧪 Testing

Install dev dependencies and run the test suite with `pytest`:

```bash
pip install -e ".[dev]"
python -m pytest
```

The test suite includes **29 automated tests** covering model validation, secret masking, CLI commands, AST execution-flow & Mermaid diagram generation, Gemini mocking, Reveal.js slide/HUD rendering, ElevenLabs TTS with retry logic, and FFmpeg video compositing.

---

## 🛡️ License

This project is licensed under the MIT License.
