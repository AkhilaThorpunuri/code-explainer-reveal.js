import pytest
from pathlib import Path
from code_explainer.explainer.gemini_explainer import GeminiExplainer


def test_gemini_explainer_missing_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    explainer = GeminiExplainer(api_key=None)

    with pytest.raises(ValueError, match="Gemini API key is required"):
        explainer.generate_script("print('hello')", file_path=Path("test.py"))


def test_gemini_explainer_mocked(mocker, sample_python_code):
    mock_response = mocker.MagicMock()
    mock_response.text = """{
      "title": "Mocked Walkthrough",
      "description": "Mocked description",
      "language": "python",
      "full_code": "code",
      "segments": [
        {
          "id": "seg_0",
          "title": "Intro",
          "narration": "Hello world intro",
          "highlight_lines": null,
          "slide_type": "title"
        },
        {
          "id": "seg_1",
          "title": "Code Step",
          "narration": "Explaining line 1",
          "highlight_lines": "1",
          "slide_type": "code"
        },
        {
          "id": "seg_2",
          "title": "Outro",
          "narration": "Summary outro",
          "highlight_lines": null,
          "slide_type": "summary"
        }
      ]
    }"""

    mock_client = mocker.MagicMock()
    mock_client.models.generate_content.return_value = mock_response

    mocker.patch("google.genai.Client", return_value=mock_client)

    explainer = GeminiExplainer(api_key="fake_key_123")
    script = explainer.generate_script(sample_python_code, file_path=Path("test.py"), target_duration=30.0)

    assert script.title == "Mocked Walkthrough"
    assert len(script.segments) == 3
    assert script.target_duration == 30.0
