from pathlib import Path
from code_explainer.explainer.local_explainer import LocalExplainer, detect_language


def test_detect_language():
    assert detect_language(Path("test.py")) == "python"
    assert detect_language(Path("app.js")) == "javascript"
    assert detect_language(Path("index.ts")) == "typescript"
    assert detect_language(Path("main.go")) == "go"
    assert detect_language(None) == "python"


def test_local_explainer_python(sample_python_code):
    explainer = LocalExplainer()
    script = explainer.generate_script(sample_python_code, file_path=Path("sample.py"))

    assert script.language == "python"
    assert script.full_code == sample_python_code.strip()
    assert len(script.segments) >= 3

    # First slide must be title
    assert script.segments[0].slide_type == "title"
    # Last slide must be summary
    assert script.segments[-1].slide_type == "summary"

    # Intermediate segments should be code
    code_segments = [s for s in script.segments if s.slide_type == "code"]
    assert len(code_segments) >= 1
    assert any(s.highlight_lines for s in code_segments)


def test_local_explainer_generic_code():
    js_code = """
    function multiply(x, y) {
        return x * y;
    }
    """
    explainer = LocalExplainer()
    script = explainer.generate_script(js_code, file_path=Path("math.js"))

    assert script.language == "javascript"
    assert len(script.segments) >= 3
    assert script.segments[0].slide_type == "title"
    assert script.segments[-1].slide_type == "summary"


def test_local_explainer_execution_flow():
    code = """def square(n):
    return n * n

if __name__ == "__main__":
    val = 5
    print(square(val))
"""
    explainer = LocalExplainer()
    script = explainer.generate_script(code, file_path=Path("main.py"))

    assert script.title == "Understanding main.py"
    # Verify execution flow fields are populated
    flows = [s.execution_flow for s in script.segments if s.execution_flow]
    scopes = [s.active_scope for s in script.segments if s.active_scope]
    assert len(flows) >= 3
    assert any("square" in f for f in flows)
    assert any("__main__" in s for s in scopes)
    assert any("square" in s for s in scopes)


def test_local_explainer_objective_and_mermaid_diagram():
    code = """def multiply(a, b):
    \"\"\"Multiply two numbers.\"\"\"
    return a * b

if __name__ == "__main__":
    result = multiply(4, 5)
    print(result)
"""
    explainer = LocalExplainer()
    script = explainer.generate_script(code, file_path=Path("math_ops.py"))

    # Slide 0: Title
    assert script.segments[0].slide_type == "title"
    # Slide 1: Objective
    assert script.segments[1].slide_type == "objective"
    assert script.segments[1].key_points is not None
    assert len(script.segments[1].key_points) >= 3

    # Slide 2: Mermaid Diagram
    assert script.segments[2].slide_type == "diagram"
    assert script.segments[2].diagram_code is not None
    assert "flowchart TD" in script.segments[2].diagram_code
    assert "multiply" in script.segments[2].diagram_code


def test_components_of_agents_explanation():
    p = Path("samples/components-of-agents.py")
    if not p.exists():
        return
    explainer = LocalExplainer()
    script = explainer.generate_script(p.read_text(encoding="utf-8"), file_path=p)

    # 1. Title must be about Components of Agents, NOT LLM vs Agent
    assert "Components of Agents" in script.segments[0].title
    assert "versus Autonomous Agents" not in script.segments[0].narration

    # 2. Objective must define the 4 components and prompt peeking
    obj_seg = script.segments[1]
    assert obj_seg.slide_type == "objective"
    assert "Components of Agents" in obj_seg.title
    assert "An agent = LLM (brain)" in obj_seg.narration

    # 3. Diagram must show Home Chef, Recipe finder, and Event Bus, and NOT calculator or dates
    diag_seg = script.segments[2]
    assert diag_seg.slide_type == "diagram"
    assert "Home Chef" in diag_seg.diagram_code
    assert "Recipe finder" in diag_seg.diagram_code or "find_recipe" in diag_seg.diagram_code
    assert "calculator" not in diag_seg.diagram_code.lower()
    assert "todays_date" not in diag_seg.diagram_code.lower()

    # 4. Code segments must mention find_recipe and Home Chef accurately
    tool_segs = [s for s in script.segments if "find_recipe" in s.title or "find_recipe" in s.narration]
    assert len(tool_segs) >= 1

    agent_segs = [s for s in script.segments if "Home Chef" in s.title or "Home Chef" in s.narration]
    assert len(agent_segs) >= 1

    # 5. Must have prompt inspection verification
    peek_segs = [s for s in script.segments if "Prompt" in s.title or "Component" in s.title or "Verification" in s.title]
    assert len(peek_segs) >= 1


def test_llm_vs_agent_explanation():
    p = Path("samples/llm_vs_agent.py")
    if not p.exists():
        return
    explainer = LocalExplainer()
    script = explainer.generate_script(p.read_text(encoding="utf-8"), file_path=p)

    # 1. Title must be about LLM vs Agent
    assert "LLM vs Agent" in script.segments[0].title

    # 2. Objective must define the comparison
    obj_seg = script.segments[1]
    assert obj_seg.slide_type == "objective"
    assert "LLM vs Agent" in obj_seg.title

    # 3. Diagram must show Careful Assistant and the 3 discovered tools
    diag_seg = script.segments[2]
    assert diag_seg.slide_type == "diagram"
    assert "calculator" in diag_seg.diagram_code.lower()
    assert "today's date" in diag_seg.diagram_code.lower() or "todays_date" in diag_seg.diagram_code.lower()
    assert "days between" in diag_seg.diagram_code.lower() or "days_between" in diag_seg.diagram_code.lower()


def test_agents_in_sequence_explanation():
    p = Path("samples/4_2_aents_in_sequence.py")
    if not p.exists():
        return
    explainer = LocalExplainer()
    script = exp_script = explainer.generate_script(p.read_text(encoding="utf-8"), file_path=p)

    # 1. Title must be about Agents in Sequence
    assert "Agents in Sequence" in script.segments[0].title
    assert "assembly line" in script.segments[0].narration.lower()

    # 2. Objective must define the sequential crew mission
    obj_seg = script.segments[1]
    assert obj_seg.slide_type == "objective"
    assert "Agents in Sequence" in obj_seg.title
    assert "sequential" in obj_seg.narration.lower()

    # 3. Diagram must show the 3 agents, tasks, context connections, and telemetry
    diag_seg = script.segments[2]
    assert diag_seg.slide_type == "diagram"
    diag_lower = diag_seg.diagram_code.lower()
    assert "researcher" in diag_lower
    assert "writer" in diag_lower
    assert "editor" in diag_lower
    assert "context=[research]" in diag_lower
    assert "context=[write]" in diag_lower
    assert "timeline" in diag_lower

    # 4. Must have dedicated slides for the pipeline components
    telemetry_segs = [s for s in script.segments if "telemetry" in s.title.lower() or "timeline" in s.title.lower()]
    assert len(telemetry_segs) >= 2  # Event Telemetry + Timeline Verification

    agent_segs = [s for s in script.segments if "specialized agents" in s.title.lower() or "researcher" in s.title.lower()]
    assert len(agent_segs) >= 1

    task_segs = [s for s in script.segments if "chaining" in s.title.lower() or "context" in s.title.lower()]
    assert len(task_segs) >= 1

    kickoff_segs = [s for s in script.segments if "orchestration" in s.title.lower() or "kickoff" in s.title.lower()]
    assert len(kickoff_segs) >= 1

    article_segs = [s for s in script.segments if "final article" in s.title.lower()]
    assert len(article_segs) >= 1

    # 5. Must NOT have any incorrect single-agent prompt inspection text
    all_text = " ".join([s.title + " " + s.narration for s in script.segments]).lower()
    assert "find_recipe" not in all_text
    assert "home chef" not in all_text
    assert "llmcallstartedevent" not in all_text



