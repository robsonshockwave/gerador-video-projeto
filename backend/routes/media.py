from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from database import read_json, upsert_json, update_project_status
from backend.routes.projects import project_dir
from backend.services.media_collector import media_collector_service
from backend.services.tts import tts_service

router = APIRouter()


class MediaSavePayload(BaseModel):
    voice: dict
    scenes: list[dict]
    music_selected: dict | None = None
    music_volume: int = 15


class VoicePreviewPayload(BaseModel):
    gender: str = "feminina"
    speed: float = 1.0


@router.get("/projects/{project_id}/media")
async def get_media_options(project_id: int) -> dict:
    media_data = read_json("media_configs", project_id)
    if media_data:
        return media_data
    script_data = read_json("scripts", project_id)
    if not script_data:
        raise HTTPException(status_code=400, detail="Gere o roteiro antes de configurar a midia")
    payload = media_collector_service.build_options(script_data["sections"])
    upsert_json("media_configs", project_id, payload)
    update_project_status(project_id, "midia sugerida")
    return payload


@router.post("/projects/{project_id}/media/save")
async def save_media(project_id: int, payload: MediaSavePayload) -> dict:
    script_data = read_json("scripts", project_id)
    if not script_data:
        raise HTTPException(status_code=400, detail="Roteiro nao encontrado")
    voice_name = "pt-BR-Wavenet-B" if payload.voice.get("gender", "feminina") == "masculina" else "pt-BR-Wavenet-A"
    audio_info = tts_service.synthesize(
        project_dir(project_id),
        script_data["sections"],
        voice_name,
        float(payload.voice.get("speed", 1.0)),
    )
    data = payload.model_dump()
    data["voice"]["narration_path"] = audio_info["narration_path"]
    data["voice"]["timestamps"] = audio_info["timestamps"]
    upsert_json("media_configs", project_id, data)
    update_project_status(project_id, "midia configurada")
    return data


@router.post("/projects/{project_id}/media/voice-preview")
async def voice_preview(project_id: int, payload: VoicePreviewPayload) -> dict:
    return {
        "url": "https://cdn.pixabay.com/download/audio/2022/03/10/audio_a6b2eb3b5a.mp3?filename=deep-ambient-11191.mp3",
        "label": f"Amostra {payload.gender} {payload.speed}x",
    }
