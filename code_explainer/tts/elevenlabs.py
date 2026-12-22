import time
import httpx
from pathlib import Path
from typing import Optional
from code_explainer.config import Settings, get_settings


class ElevenLabsClient:
    """Client for generating voiceovers using the ElevenLabs Text-to-Speech API."""

    BASE_URL = "https://api.elevenlabs.io/v1"

    def __init__(
        self,
        api_key: Optional[str] = None,
        voice_id: Optional[str] = None,
        model_id: Optional[str] = None,
        max_retries: int = 3,
        backoff_factor: float = 2.0
    ):
        settings: Settings = get_settings()
        self.api_key = api_key or settings.get_elevenlabs_api_key()
        self.voice_id = voice_id or settings.elevenlabs_voice_id
        self.model_id = model_id or settings.elevenlabs_model_id
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor

    def generate_speech(
        self,
        text: str,
        output_file: Path,
        voice_id: Optional[str] = None,
        model_id: Optional[str] = None
    ) -> Path:
        """
        Synthesize speech from text and write the resulting MP3 audio to output_file.
        Includes automatic retry with exponential backoff for network disconnects.
        """
        if not self.api_key:
            raise ValueError(
                "ElevenLabs API Key is missing. "
                "Please configure ELEVENLABS_API_KEY in your .env file or environment, "
                "or pass it via --api-key."
            )

        v_id = voice_id or self.voice_id
        m_id = model_id or self.model_id

        url = f"{self.BASE_URL}/text-to-speech/{v_id}"
        headers = {
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
            "xi-api-key": self.api_key
        }
        payload = {
            "text": text,
            "model_id": m_id,
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75
            }
        }

        timeout = httpx.Timeout(60.0, connect=15.0, read=45.0, write=15.0)

        for attempt in range(1, self.max_retries + 1):
            try:
                with httpx.Client(timeout=timeout) as client:
                    response = client.post(url, json=payload, headers=headers)
                    
                    if response.status_code == 401:
                        raise PermissionError(
                            "ElevenLabs Authentication Failed: Invalid API Key. "
                            "Please check your ELEVENLABS_API_KEY."
                        )
                    elif response.status_code == 404:
                        raise ValueError(
                            f"ElevenLabs Voice ID '{v_id}' not found. "
                            "Please verify the voice ID or use the default voice."
                        )
                    elif response.status_code == 429:
                        # Rate limit: check Retry-After header or wait with backoff
                        retry_after = float(response.headers.get("Retry-After", self.backoff_factor * attempt))
                        if attempt < self.max_retries:
                            time.sleep(retry_after)
                            continue
                        raise RuntimeError(f"ElevenLabs rate limit exceeded (status 429): {response.text}")
                    elif response.status_code >= 500:
                        # Server-side temporary error: retry
                        if attempt < self.max_retries:
                            time.sleep(self.backoff_factor * attempt)
                            continue
                        raise RuntimeError(
                            f"ElevenLabs server error with status {response.status_code}: {response.text}"
                        )
                    elif response.status_code != 200:
                        raise RuntimeError(
                            f"ElevenLabs TTS failed with status {response.status_code}: {response.text}"
                        )

                    output_file.parent.mkdir(parents=True, exist_ok=True)
                    output_file.write_bytes(response.content)
                    return output_file

            except (httpx.RequestError, httpx.HTTPError) as exc:
                if attempt < self.max_retries:
                    wait_time = self.backoff_factor * attempt
                    time.sleep(wait_time)
                    continue
                raise ConnectionError(
                    f"Network error connecting to ElevenLabs API after {self.max_retries} attempts: {exc}"
                ) from exc

        return output_file
