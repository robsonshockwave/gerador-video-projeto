from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]


@dataclass
class Settings:
    youtube_api_key: str = os.getenv("YOUTUBE_API_KEY", "")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    google_tts_credentials: str = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
    pexels_api_key: str = os.getenv("PEXELS_API_KEY", "")
    pixabay_api_key: str = os.getenv("PIXABAY_API_KEY", "")
    app_env: str = os.getenv("APP_ENV", "development")

    def api_status(self) -> dict[str, bool]:
        return {
            "youtube": bool(self.youtube_api_key),
            "anthropic": bool(self.anthropic_api_key),
            "google_tts": bool(self.google_tts_credentials),
            "pexels": bool(self.pexels_api_key),
            "pixabay": bool(self.pixabay_api_key),
        }


settings = Settings()
