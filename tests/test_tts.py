import pytest
import httpx
from pathlib import Path
from code_explainer.tts.elevenlabs import ElevenLabsClient
from code_explainer.tts.audio_utils import get_audio_duration, create_silence_audio, concatenate_audio_segments


def test_elevenlabs_missing_key(mocker):
    mocker.patch("code_explainer.tts.elevenlabs.get_settings", return_value=mocker.MagicMock(
        get_elevenlabs_api_key=lambda: None,
        elevenlabs_voice_id="21m00Tcm4TlvDq8ikWAM",
        elevenlabs_model_id="eleven_multilingual_v2"
    ))
    client = ElevenLabsClient(api_key=None)

    with pytest.raises(ValueError, match="ElevenLabs API Key is missing"):
        client.generate_speech("Hello world", Path("test.mp3"))


def test_elevenlabs_mocked_success(mocker, tmp_path):
    mock_post = mocker.MagicMock()
    mock_post.status_code = 200
    mock_post.content = b"fake_mp3_binary_data"

    mocker.patch("httpx.Client.post", return_value=mock_post)

    client = ElevenLabsClient(api_key="valid_test_key", voice_id="voice_123")
    out_mp3 = tmp_path / "speech.mp3"
    result = client.generate_speech("Hello code explainer!", out_mp3)

    assert result.exists()
    assert result.read_bytes() == b"fake_mp3_binary_data"


def test_elevenlabs_retry_on_disconnect(mocker, tmp_path):
    mock_post = mocker.patch("httpx.Client.post", side_effect=[
        httpx.RemoteProtocolError("Server disconnected"),
        mocker.MagicMock(status_code=200, content=b"recovered_audio")
    ])

    client = ElevenLabsClient(
        api_key="valid_test_key",
        voice_id="voice_123",
        max_retries=2,
        backoff_factor=0.01
    )
    out_mp3 = tmp_path / "retry_speech.mp3"
    result = client.generate_speech("Testing retry logic", out_mp3)

    assert result.exists()
    assert result.read_bytes() == b"recovered_audio"
    assert mock_post.call_count == 2


def test_create_silence_and_duration(tmp_path):
    silence_file = tmp_path / "silence_test.mp3"
    create_silence_audio(1.0, silence_file)

    assert silence_file.exists()
    duration = get_audio_duration(silence_file)
    assert 0.8 <= duration <= 1.3


def test_concatenate_audio_segments(tmp_path):
    seg1 = tmp_path / "s1.mp3"
    seg2 = tmp_path / "s2.mp3"
    create_silence_audio(1.0, seg1)
    create_silence_audio(1.0, seg2)

    concat_out = tmp_path / "concat.mp3"
    result_path, manifest = concatenate_audio_segments([seg1, seg2], concat_out, pause_between=0.5, temp_dir=tmp_path)

    assert result_path.exists()
    assert len(manifest) == 2
    assert manifest[0]["slideIndex"] == 0
    assert manifest[1]["slideIndex"] == 1
    total_dur = get_audio_duration(result_path)
    assert total_dur >= 2.0
