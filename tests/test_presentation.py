from pathlib import Path
from code_explainer.presentation.generator import PresentationGenerator
from code_explainer.models import PresentationConfig


def test_presentation_generator_render(sample_script, tmp_path):
    generator = PresentationGenerator()
    out_file = tmp_path / "presentation.html"
    config = PresentationConfig(width=1920, height=1080)

    result_path = generator.render(
        script=sample_script,
        output_file=out_file,
        config=config,
        file_name="calculator.py"
    )

    assert result_path.exists()
    content = result_path.read_text(encoding="utf-8")

    # Verify key structure elements
    assert "reveal.css" in content
    assert sample_script.title in content
    assert "calculator.py" in content
    assert "data-line-numbers=\"3-4\"" in content
    assert "playTimeline" in content
    assert "window.__presentationFinished" in content


def test_presentation_generator_with_execution_flow(tmp_path):
    from code_explainer.models import ExplainerScript, CodeSegment

    script = ExplainerScript(
        title="Execution Flow Demo",
        language="python",
        full_code="print('demo')",
        segments=[
            CodeSegment(
                id="seg_0",
                title="Intro",
                narration="Intro",
                slide_type="title"
            ),
            CodeSegment(
                id="seg_1",
                title="Call Flow",
                narration="Calling function",
                highlight_lines="1",
                slide_type="code",
                execution_flow="Main -> test_func()",
                active_scope="test_func",
                flow_step="Function Call"
            ),
            CodeSegment(
                id="seg_2",
                title="Summary",
                narration="Recap",
                slide_type="summary"
            )
        ]
    )

    generator = PresentationGenerator()
    out_file = tmp_path / "flow_deck.html"
    result = generator.render(script, out_file)

    assert result.exists()
    html = result.read_text(encoding="utf-8")
    assert "flow-hud" in html
    assert "Main" in html
    assert "test_func()" in html
    assert "Function Call" in html


def test_presentation_generator_comparative_summary(tmp_path):
    from code_explainer.models import ExplainerScript, CodeSegment

    script = ExplainerScript(
        title="LLM vs Agent: Execution & Comparison Walkthrough",
        language="python",
        full_code="print('compare')",
        segments=[
            CodeSegment(
                id="seg_0",
                title="Intro",
                narration="Welcome to LLM vs Agent",
                slide_type="title",
                flow_step="Overview"
            ),
            CodeSegment(
                id="seg_1",
                title="Part 1: Standalone LLM",
                narration="Plain LLM call",
                highlight_lines="1",
                slide_type="code",
                execution_flow="Direct Execution -> LLM",
                active_scope="llm",
                flow_step="Plain LLM"
            ),
            CodeSegment(
                id="seg_2",
                title="Comparative Analysis: LLM vs Agent",
                narration="Comparison against truth",
                highlight_lines="1",
                slide_type="code",
                execution_flow="Comparative Analysis -> LLM vs Agent vs Truth",
                active_scope="comparison",
                flow_step="Comparison"
            ),
            CodeSegment(
                id="seg_summary",
                title="Summary",
                narration="Recap of comparison",
                slide_type="summary"
            )
        ]
    )

    generator = PresentationGenerator()
    out_file = tmp_path / "compare_deck.html"
    result = generator.render(script, out_file)

    assert result.exists()
    html = result.read_text(encoding="utf-8")
    assert "Plain LLM Paradigm" in html
    assert "Autonomous Agent Paradigm" in html
    assert "Ground Truth Verification" in html
    assert "Plain LLM" in html
    assert "Comparison" in html


def test_presentation_generator_objective_and_diagram(tmp_path):
    from code_explainer.models import ExplainerScript, CodeSegment

    script = ExplainerScript(
        title="Mermaid & Objective Demo",
        language="python",
        full_code="print('hello')",
        segments=[
            CodeSegment(
                id="seg_0",
                title="Title",
                narration="Intro",
                slide_type="title"
            ),
            CodeSegment(
                id="seg_obj",
                title="Mission Objective",
                narration="Explain objective",
                slide_type="objective",
                key_points=["Point 1: Setup", "Point 2: Execution", "Point 3: Validation"]
            ),
            CodeSegment(
                id="seg_diag",
                title="Architecture & Flow",
                narration="Explain diagram",
                slide_type="diagram",
                diagram_code="flowchart TD\n    A --> B"
            ),
            CodeSegment(
                id="seg_code",
                title="Code Step",
                narration="Run code",
                slide_type="code",
                highlight_lines="1"
            ),
            CodeSegment(
                id="seg_summary",
                title="Summary",
                narration="Done",
                slide_type="summary"
            )
        ]
    )

    generator = PresentationGenerator()
    out_file = tmp_path / "diagram_deck.html"
    result = generator.render(script, out_file)

    assert result.exists()
    html = result.read_text(encoding="utf-8")
    assert "objective-card" in html
    assert "Mission Objective" in html
    assert "Point 1: Setup" in html
    assert "diagram-canvas" in html
    assert "mermaid" in html
    assert "flowchart TD" in html
    assert "mermaid.initialize" in html



