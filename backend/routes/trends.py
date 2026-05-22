from __future__ import annotations

from fastapi import APIRouter, HTTPException

from database import fetch_one, read_json, upsert_json, update_project_status
from backend.services.youtube_trends import YouTubeTrendsService

router = APIRouter()
service = YouTubeTrendsService()


@router.post("/projects/{project_id}/trends")
async def fetch_trends(project_id: int) -> dict:
    project = fetch_one("SELECT * FROM projects WHERE id = ?", (project_id,))
    if not project:
        raise HTTPException(status_code=404, detail="Projeto nao encontrado")
    payload = service.fetch(project["niche"])
    upsert_json("trends", project_id, payload)
    update_project_status(project_id, "tendencias coletadas")
    return payload


@router.get("/projects/{project_id}/trends")
async def get_trends(project_id: int) -> dict:
    data = read_json("trends", project_id)
    if not data:
        raise HTTPException(status_code=404, detail="Tendencias ainda nao geradas")
    return data
