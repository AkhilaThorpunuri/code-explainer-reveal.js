from __future__ import annotations

from typing import List, Optional, Literal
from pydantic import BaseModel, Field


class CodeSegment(BaseModel):
    """Represents a single explained segment/step in the educational presentation."""
    id: str = Field(description="Unique segment identifier, e.g. 'seg_1'")
    title: str = Field(description="Short human-readable title for this step")
    narration: str = Field(description="Beginner-friendly spoken narration for this step")
    highlight_lines: Optional[str] = Field(
        default=None,
        description="Line range or Reveal.js highlight spec (e.g. '1-4', '5,7', '1-3|4-6')"
    )
    code_override: Optional[str] = Field(
        default=None,
        description="Optional custom code snippet for this slide; if None, uses presentation's full_code"
    )
    slide_type: Literal["title", "objective", "diagram", "code", "summary"] = Field(
        default="code",
        description="Type of slide layout to display"
    )
    diagram_code: Optional[str] = Field(
        default=None,
        description="Mermaid diagram definition string for 'diagram' slide_type"
    )
    key_points: Optional[List[str]] = Field(
        default=None,
        description="Optional list of key takeaways or bullet points for 'objective' or 'summary' slide_type"
    )
    audio_file: Optional[str] = Field(
        default=None,
        description="Path to synthesized audio file for this segment"
    )
    duration_seconds: Optional[float] = Field(
        default=None,
        description="Exact duration of the synthesized audio in seconds"
    )
    execution_flow: Optional[str] = Field(
        default=None,
        description="Visual execution flow or step indicator, e.g. 'Main Entry ➔ binary_search(arr, target)'"
    )
    active_scope: Optional[str] = Field(
        default=None,
        description="Currently active function or scope name, e.g. 'binary_search' or '__main__'"
    )
    flow_step: Optional[str] = Field(
        default=None,
        description="Short tag for current flow stage, e.g. 'Function Call', 'Loop Evaluation', 'Return Hand-off'"
    )
    call_stack: Optional[List[str]] = Field(
        default=None,
        description="Optional active call stack frames, e.g. ['__main__', 'binary_search']"
    )


class ExplainerScript(BaseModel):
    """Complete educational script containing all segments and presentation metadata."""
    title: str = Field(description="Title of the educational presentation")
    description: Optional[str] = Field(default="", description="High level overview or concept summary")
    language: str = Field(default="python", description="Programming language for syntax highlighting")
    full_code: str = Field(description="The source code being explained")
    segments: List[CodeSegment] = Field(default_factory=list, description="Ordered list of explanation segments")
    target_duration: Optional[float] = Field(
        default=None,
        description="Optional target duration for the entire video in seconds"
    )

    def total_estimated_words(self) -> int:
        return sum(len(seg.narration.split()) for seg in self.segments)


class PresentationConfig(BaseModel):
    """Configuration for Reveal.js styling and dimensions."""
    theme: str = Field(default="white", description="Base Reveal.js theme (clean light)")
    width: int = Field(default=1920, description="Video width in pixels")
    height: int = Field(default=1080, description="Video height in pixels")
    code_theme: str = Field(
        default="atom-one-light",
        description="Highlight.js theme (e.g. 'atom-one-light', 'github', 'vs')"
    )
    transition: str = Field(default="fade", description="Slide transition effect")
    pause_after_segment: float = Field(
        default=0.6,
        description="Buffer time (seconds) to pause after each segment narration finishes"
    )
