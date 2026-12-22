from __future__ import annotations

from pathlib import Path
from typing import Optional
from jinja2 import Environment, FileSystemLoader
from code_explainer.models import ExplainerScript, PresentationConfig


class PresentationGenerator:
    """Generates a self-contained Reveal.js HTML presentation from an ExplainerScript."""

    def __init__(self, templates_dir: Optional[Path] = None):
        if templates_dir is None:
            self.templates_dir = Path(__file__).parent / "templates"
        else:
            self.templates_dir = templates_dir

        self.env = Environment(
            loader=FileSystemLoader(str(self.templates_dir)),
            autoescape=True
        )

    def render(
        self,
        script: ExplainerScript,
        output_file: Path,
        config: Optional[PresentationConfig] = None,
        file_name: str = "main.py"
    ) -> Path:
        """
        Render the presentation HTML and write it to output_file.
        """
        if config is None:
            config = PresentationConfig()

        styles_css_path = self.templates_dir / "styles.css"
        player_js_path = self.templates_dir / "player.js"

        styles_css = styles_css_path.read_text(encoding="utf-8") if styles_css_path.exists() else ""
        player_js = player_js_path.read_text(encoding="utf-8") if player_js_path.exists() else ""

        # Determine whether this script contains comparative analysis
        is_comparison = any(
            "comparison" in (seg.flow_step or "").lower()
            or "comparison" in (seg.active_scope or "").lower()
            or "comparison" in (seg.execution_flow or "").lower()
            for seg in script.segments
        ) or (" vs " in script.title.lower() or "comparison" in script.title.lower())

        # Extract dynamic roadmap milestones from script segments
        detected_steps: list[str] = []
        for seg in script.segments:
            step_name = seg.flow_step or seg.active_scope
            if step_name and step_name not in ["Overview", "Recap", "Summary"] and step_name not in detected_steps:
                detected_steps.append(step_name)

        if not detected_steps:
            roadmap_steps = ["Entry Point", "Parameters & State", "Execution Logic", "Return Value"]
        elif len(detected_steps) <= 4:
            roadmap_steps = detected_steps
        else:
            mid1 = len(detected_steps) // 3
            mid2 = (len(detected_steps) * 2) // 3
            roadmap_steps = [detected_steps[0], detected_steps[mid1], detected_steps[mid2], detected_steps[-1]]

        template = self.env.get_template("index.html.jinja2")
        rendered_html = template.render(
            script=script,
            config=config,
            file_name=file_name,
            styles_css=styles_css,
            player_js=player_js,
            roadmap_steps=roadmap_steps,
            is_comparison=is_comparison
        )

        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(rendered_html, encoding="utf-8")
        return output_file
