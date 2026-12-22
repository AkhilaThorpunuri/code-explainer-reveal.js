from code_explainer.models import CodeSegment, ExplainerScript, PresentationConfig


def test_code_segment_model():
    seg = CodeSegment(
        id="step_1",
        title="First Step",
        narration="Here is what this step does.",
        highlight_lines="1-5",
        slide_type="code"
    )
    assert seg.id == "step_1"
    assert seg.highlight_lines == "1-5"
    assert seg.slide_type == "code"


def test_explainer_script_word_count(sample_script):
    count = sample_script.total_estimated_words()
    assert count > 0
    assert len(sample_script.segments) == 4


def test_presentation_config_defaults():
    config = PresentationConfig()
    assert config.width == 1920
    assert config.height == 1080
    assert config.theme == "white"
    assert config.pause_after_segment == 0.6
