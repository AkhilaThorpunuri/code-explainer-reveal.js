from __future__ import annotations

import os
from pathlib import Path
from typing import Optional
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # ElevenLabs credentials
    elevenlabs_api_key: Optional[SecretStr] = Field(
        default=None,
        validation_alias="ELEVENLABS_API_KEY",
        description="API Key for ElevenLabs Text-to-Speech"
    )
    elevenlabs_voice_id: str = Field(
        default="21m00Tcm4TlvDq8ikWAM",  # Rachel
        validation_alias="ELEVENLABS_VOICE_ID",
        description="ElevenLabs Voice ID for narration"
    )
    elevenlabs_model_id: str = Field(
        default="eleven_multilingual_v2",
        validation_alias="ELEVENLABS_MODEL_ID",
        description="ElevenLabs Model ID"
    )

    # Google Gemini credentials (optional)
    gemini_api_key: Optional[SecretStr] = Field(
        default=None,
        validation_alias="GEMINI_API_KEY",
        description="Optional Google Gemini API key for AI script generation"
    )
    gemini_model: str = Field(
        default="gemini-2.5-flash",
        validation_alias="GEMINI_MODEL",
        description="Google Gemini model name"
    )

    # Video defaults
    default_video_width: int = Field(default=1920, validation_alias="DEFAULT_VIDEO_WIDTH")
    default_video_height: int = Field(default=1080, validation_alias="DEFAULT_VIDEO_HEIGHT")
    default_fps: int = Field(default=30, validation_alias="DEFAULT_FPS")

    # Working paths
    temp_dir_base: Path = Field(
        default_factory=lambda: Path(os.getenv("TEMP", "temp")) / "code_explainer"
    )

    def get_elevenlabs_api_key(self) -> Optional[str]:
        """Safely extract ElevenLabs API key as plain string."""
        if self.elevenlabs_api_key:
            return self.elevenlabs_api_key.get_secret_value()
        return None

    def get_gemini_api_key(self) -> Optional[str]:
        """Safely extract Gemini API key as plain string."""
        if self.gemini_api_key:
            return self.gemini_api_key.get_secret_value()
        return None


def get_settings() -> Settings:
    """Get populated settings instance."""
    return Settings()
