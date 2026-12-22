from code_explainer.tts.elevenlabs import ElevenLabsClient
from code_explainer.tts.audio_utils import (
    get_audio_duration,
    create_silence_audio,
    concatenate_audio_segments
)

__all__ = [
    "ElevenLabsClient",
    "get_audio_duration",
    "create_silence_audio",
    "concatenate_audio_segments",
]
