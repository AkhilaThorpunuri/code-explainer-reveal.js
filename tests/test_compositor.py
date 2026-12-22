import pytest
from pathlib import Path
from code_explainer.video.compositor import VideoCompositor


def test_video_compositor_missing_files(tmp_path):
    compositor = VideoCompositor()
    with pytest.raises(FileNotFoundError, match="Video file not found"):
        compositor.mux_video_and_audio(tmp_path / "missing.webm", tmp_path / "audio.mp3", tmp_path / "out.mp4")


def test_video_compositor_mocked_mux(mocker, tmp_path):
    video = tmp_path / "test.webm"
    video.write_bytes(b"dummy_video_bytes")
    audio = tmp_path / "test.mp3"
    audio.write_bytes(b"dummy_audio_bytes")
    out_mp4 = tmp_path / "final.mp4"

    mocker.patch("code_explainer.video.compositor.get_audio_duration", return_value=5.0)

    def fake_subprocess_run(cmd, **kwargs):
        out_mp4.write_bytes(b"dummy_mp4_content")
        return mocker.MagicMock(returncode=0)

    mocker.patch("subprocess.run", side_effect=fake_subprocess_run)

    compositor = VideoCompositor()
    result = compositor.mux_video_and_audio(video, audio, out_mp4)

    assert result.exists()
    assert result.stat().st_size > 0
