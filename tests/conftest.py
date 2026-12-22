import pytest
from pathlib import Path
from code_explainer.models import ExplainerScript, CodeSegment


@pytest.fixture
def sample_python_code() -> str:
    return """def add(a, b):
    # Sum two numbers
    result = a + b
    return result
"""


@pytest.fixture
def sample_script(sample_python_code: str) -> ExplainerScript:
    return ExplainerScript(
        title="Test Addition Walkthrough",
        description="Testing code explainer walkthrough",
        language="python",
        full_code=sample_python_code,
        segments=[
            CodeSegment(
                id="seg_0",
                title="Introduction",
                narration="Welcome to this addition function explanation.",
                highlight_lines=None,
                slide_type="title"
            ),
            CodeSegment(
                id="seg_1",
                title="Function Definition",
                narration="Here we define the function add with arguments a and b.",
                highlight_lines="1",
                slide_type="code"
            ),
            CodeSegment(
                id="seg_2",
                title="Calculation and Return",
                narration="We compute the sum and return it to the caller.",
                highlight_lines="3-4",
                slide_type="code"
            ),
            CodeSegment(
                id="seg_3",
                title="Summary",
                narration="And that concludes our addition walkthrough.",
                highlight_lines=None,
                slide_type="summary"
            )
        ]
    )
