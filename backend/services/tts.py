from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .settings import settings


class TTSService:
    def synthesize(self, project_dir: Path, sections: list[dict[str, Any]], voice_name: str, speaking_rate: float) -> dict[str, Any]:
        audio_dir = project_dir / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)
        narration_path = audio_dir / "narration.mp3"
        timestamps_path = audio_dir / "timestamps.json"

        timestamps = []
        cursor = 0.0
        for section in sections:
            duration = max(float(section.get("estimated_seconds", 12)), 8.0)
            timestamps.append(
                {
                    "section_id": section["id"],
                    "start": round(cursor, 2),
                    "end": round(cursor + duration, 2),
                    "text": section["text"],
                }
            )
            cursor += duration

        if settings.google_tts_credentials:
            try:
                from google.cloud import texttospeech

                client = texttospeech.TextToSpeechClient()
                input_text = "\n\n".join(section["text"] for section in sections)
                synthesis_input = texttospeech.SynthesisInput(text=input_text)
                voice = texttospeech.VoiceSelectionParams(language_code="pt-BR", name=voice_name)
                audio_config = texttospeech.AudioConfig(
                    audio_encoding=texttospeech.AudioEncoding.MP3,
                    speaking_rate=speaking_rate,
                )
                response = client.synthesize_speech(
                    input=synthesis_input,
                    voice=voice,
                    audio_config=audio_config,
                )
                narration_path.write_bytes(response.audio_content)
            except Exception:
                narration_path.write_bytes(b"")
        else:
            narration_path.write_bytes(b"")

        timestamps_path.write_text(json.dumps(timestamps, ensure_ascii=False, indent=2), encoding="utf-8")
        return {
            "narration_path": str(narration_path.relative_to(project_dir.parents[1])),
            "timestamps_path": str(timestamps_path.relative_to(project_dir.parents[1])),
            "timestamps": timestamps,
        }


tts_service = TTSService()
