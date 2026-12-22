from __future__ import annotations

import json
from pathlib import Path
from typing import Optional
from code_explainer.config import Settings, get_settings
from code_explainer.explainer.base import BaseExplainer
from code_explainer.explainer.local_explainer import detect_language
from code_explainer.models import ExplainerScript, CodeSegment


class GeminiExplainer(BaseExplainer):
    """
    Optional explanation generator using Google Gemini API.
    Does not use OpenAI APIs.
    """

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        settings: Settings = get_settings()
        self.api_key = api_key or settings.get_gemini_api_key()
        self.model = model or settings.gemini_model

    def generate_script(
        self,
        source_code: str,
        file_path: Optional[Path] = None,
        target_duration: Optional[float] = None
    ) -> ExplainerScript:
        if not self.api_key:
            raise ValueError(
                "Gemini API key is required when using GeminiExplainer. "
                "Please set the GEMINI_API_KEY environment variable in your .env file or system environment, "
                "or run with the default offline explainer."
            )

        try:
            from google import genai
            from google.genai import types
        except ImportError:
            raise ImportError(
                "google-genai package is not installed. "
                "Please install it using: pip install google-genai"
            )

        language = detect_language(file_path)
        file_name = file_path.name if file_path else "main"

        # Calculate pacing guideline based on target duration (approx 130-150 words per minute)
        target_words_hint = ""
        if target_duration:
            target_words = int((target_duration / 60.0) * 140)
            target_words_hint = (
                f"\nCRITICAL PACING CONSTRAINT: The total narration across all segments combined must be "
                f"approximately {target_words} words so that spoken audio matches the target duration of "
                f"{int(target_duration)} seconds."
            )

        prompt = f"""
You are an expert computer science educator creating a beginner-friendly animated code walkthrough video.
The video will be rendered using Reveal.js slides with progressive syntax-highlighted line highlights and synchronized voiceover.

File: {file_name}
Language: {language}
Source Code:
```
{source_code}
```
{target_words_hint}

Your goal:
1. DEEPLY UNDERSTAND WHAT THE PROGRAM IS ABOUT:
   - Carefully examine the file's docstrings, comments, section banners, variable names, and code logic to identify the true topic and pedagogical purpose.
   - Do NOT give generic syntax explanations (never say generic things like "we define an if statement" or "we define a function" without explaining its actual real-world meaning).
   - Explain WHAT is happening in the program and WHY each line exists in context of the overall problem.

2. DETECT AND EMPHASIZE ANY COMPARISONS:
   - If the code demonstrates a comparison or benchmark (e.g. LLM vs Agent, Algorithm A vs B, Iterative vs Recursive, Plain Model vs Tool-Augmented Agent, Baseline vs Ground Truth):
     * The video MUST center on this comparison!
     * Clearly contrast the different approaches, explaining how each works, why one succeeds or fails, and what the differences in their outputs/behaviors are.
     * Include a dedicated comparative analysis segment contrasting the results and takeaways!

3. TRACE THE COMPLETE RUNTIME EXECUTION FLOW:
   - Follow the actual execution order: Setup & inputs -> Approach 1 execution -> Approach 2 execution -> Benchmark/truth verification -> Comparative outcome.
   - Trace function invocations: show how callers invoke functions, what arguments are passed, and how execution control transfers.
   - Trace execution inside functions: variable state changes, loop iterations, conditional branches.
   - Trace return hand-offs: show how values return back to the caller and how the caller processes them.
   - Emphasize how functions are interconnected and pass data to each other so students clearly understand the program flow.

4. The first segment MUST have slide_type="title" and introduce what this program does, highlighting any comparison being demonstrated.
5. The second segment MUST have slide_type="objective" and clearly define the problem scope, learning goals, and key_points (array of 3-4 strings).
6. The third segment MUST have slide_type="diagram" and provide a valid Mermaid.js flowchart in diagram_code visualizing function calls, data flow, decision branches, and comparisons.
7. The intermediate segments MUST have slide_type="code", with:
   - title: clear, concise headline (e.g. 'Part 1: Standalone LLM', 'Part 2: Autonomous Agent', 'Part 3: Ground Truth Benchmark', 'Comparative Analysis: LLM vs Agent')
   - highlight_lines: line numbers to highlight (e.g., "38-39", "45-63", "82-84"). Every line reference must correspond to actual line numbers in the source code!
   - narration: natural, conversational, beginner-friendly narration explaining the runtime flow, WHAT is happening, and WHY this code exists.
   - execution_flow: short breadcrumb indicating the runtime execution state (e.g., 'Approach 1 -> Plain LLM (Direct Call)', 'Approach 2 -> Agent Reasoning Loop', 'Comparative Analysis -> LLM vs Agent'). Use standard '->' arrows.
   - active_scope: currently executing function or scope name (e.g., '__main__', 'llm', 'agent', 'tools', 'benchmark', 'comparison').
   - flow_step: short tag (e.g., 'Direct Call', 'Tool Setup', 'Agent Loop', 'Ground Truth', 'Comparison').
8. The final segment MUST have slide_type="summary" and recap key takeaways, core differences, and execution flow.

Respond ONLY with valid JSON conforming to the following JSON structure:
{{
  "title": "Title of the Video",
  "description": "Short 1-2 sentence description",
  "language": "{language}",
  "full_code": {json.dumps(source_code)},
  "segments": [
    {{
      "id": "seg_0",
      "title": "Introduction",
      "narration": "Spoken introduction text...",
      "highlight_lines": null,
      "slide_type": "title",
      "execution_flow": "Program Architecture & Flow",
      "active_scope": "Overview",
      "flow_step": "Overview"
    }},
    {{
      "id": "seg_obj",
      "title": "Problem Scope & Objectives",
      "narration": "The objective of this script is to...",
      "highlight_lines": null,
      "slide_type": "objective",
      "execution_flow": "Objective & Problem Scope",
      "active_scope": "Objective",
      "flow_step": "Objective",
      "key_points": ["Understand the core problem...", "Trace execution flow...", "Compare approaches against truth..."]
    }},
    {{
      "id": "seg_diag",
      "title": "Runtime Architecture & Call Graph",
      "narration": "This flow diagram illustrates how functions interconnect...",
      "highlight_lines": null,
      "slide_type": "diagram",
      "diagram_code": "flowchart TD\\n    A[Input] --> B[Function]\\n    B --> C[Output]",
      "execution_flow": "Architecture -> Data Flow",
      "active_scope": "Architecture",
      "flow_step": "Architecture"
    }},
    {{
      "id": "seg_1",
      "title": "Execution Starts: Main Entry",
      "narration": "Execution begins here in the main block...",
      "highlight_lines": "23-24",
      "slide_type": "code",
      "execution_flow": "Main Entry -> Calling Function",
      "active_scope": "__main__",
      "flow_step": "Entry Point"
    }},
    {{
      "id": "seg_summary",
      "title": "Summary",
      "narration": "In summary, we learned...",
      "highlight_lines": null,
      "slide_type": "summary",
      "execution_flow": "Execution Complete",
      "active_scope": "Complete",
      "flow_step": "Summary"
    }}
  ]
}}
"""

        client = genai.Client(api_key=self.api_key)
        response = client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            )
        )

        response_text = response.text.strip()
        data = json.loads(response_text)
        
        # Ensure full_code is accurate to original input
        data["full_code"] = source_code
        data["language"] = language
        if target_duration:
            data["target_duration"] = target_duration

        return ExplainerScript.model_validate(data)
