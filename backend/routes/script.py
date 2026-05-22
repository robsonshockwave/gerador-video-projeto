from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from database import fetch_one, read_json, upsert_json, update_project_status
from backend.services.realtime import hub
from backend.services.script_generator import script_generator_service

router = APIRouter()


class ScriptOptions(BaseModel):
    target_minutes: int = 5
    tone: str = "educativo"
    opening_style: str = "pergunta provocativa"


class ScriptSavePayload(BaseModel):
    sections: list[dict]
    settings: dict = {}
    history: list[dict] = []


class ImprovePayload(BaseModel):
    section_id: str
    instruction: str


@router.post("/projects/{project_id}/script/generate")
async def generate_script(project_id: int, options: ScriptOptions) -> dict:
    project = fetch_one("SELECT * FROM projects WHERE id = ?", (project_id,))
    trends = read_json("trends", project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Projeto nao encontrado")
    if not trends:
        raise HTTPException(status_code=400, detail="Gere as tendencias antes do roteiro")

    payload = script_generator_service.generate_script(project, trends, options.model_dump())
    upsert_json(
        "scripts",
        project_id,
        {
            "sections": payload["sections"],
            "settings": options.model_dump(),
            "history": [],
            "source": payload.get("source"),
            "note": payload.get("note"),
            "trend_keywords": payload.get("trend_keywords", []),
        },
    )
    update_project_status(project_id, "roteiro gerado")

    for idx, section in enumerate(payload["sections"], start=1):
        hub.send_threadsafe(
            f"project:{project_id}",
            {
                "event": "script_section",
                "section": section,
                "index": idx,
                "total": len(payload["sections"]),
            },
        )
    return read_json("scripts", project_id)


@router.get("/projects/{project_id}/script")
async def get_script(project_id: int) -> dict:
    script_data = read_json("scripts", project_id)
    if not script_data:
        raise HTTPException(status_code=404, detail="Roteiro ainda nao gerado")
    return script_data


@router.post("/projects/{project_id}/script/save")
async def save_script(project_id: int, payload: ScriptSavePayload) -> dict:
    current = read_json("scripts", project_id) or {}
    upsert_json(
        "scripts",
        project_id,
        {
            **current,
            "sections": payload.sections,
            "settings": payload.settings,
            "history": payload.history,
        },
    )
    update_project_status(project_id, "roteiro salvo")
    return read_json("scripts", project_id)


@router.post("/projects/{project_id}/script/improve")
async def improve_section(project_id: int, payload: ImprovePayload) -> dict:
    script_data = read_json("scripts", project_id)
    if not script_data:
        raise HTTPException(status_code=404, detail="Roteiro nao encontrado")
    sections = script_data["sections"]
    target = next((section for section in sections if section["id"] == payload.section_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Secao nao encontrada")
    updated = script_generator_service.improve_section(target, payload.instruction)
    script_data["history"] = script_data.get("history", []) + [
        {"section_id": payload.section_id, "instruction": payload.instruction}
    ]
    upsert_json("scripts", project_id, script_data)
    return {"section": updated, "history": script_data["history"]}
