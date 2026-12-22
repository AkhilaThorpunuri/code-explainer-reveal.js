import os
from code_explainer.config import Settings


def test_settings_default_values(monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVENLABS_VOICE_ID", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    settings = Settings(_env_file=None)
    assert settings.elevenlabs_voice_id == "21m00Tcm4TlvDq8ikWAM"
    assert settings.get_elevenlabs_api_key() is None
    assert settings.get_gemini_api_key() is None


def test_settings_from_env(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test_eleven_secret_123")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "custom_voice_id")
    monkeypatch.setenv("GEMINI_API_KEY", "test_gemini_secret_456")

    settings = Settings(_env_file=None)
    assert settings.get_elevenlabs_api_key() == "test_eleven_secret_123"
    assert settings.elevenlabs_voice_id == "custom_voice_id"
    assert settings.get_gemini_api_key() == "test_gemini_secret_456"

    # Verify secret masking
    assert "test_eleven_secret_123" not in repr(settings.elevenlabs_api_key)
    assert "test_gemini_secret_456" not in repr(settings.gemini_api_key)
