from __future__ import annotations

import shutil
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from database import execute, fetch_all, fetch_one, read_json, update_project_status
from backend.services.settings import settings

BASE_DIR = Path(__file__).resolve().parents[2]
OUTPUT_ROOT = BASE_DIR / "output" / "projects"

router = APIRouter()


class ProjectCreate(BaseModel):
    name: str
    niche: str
    audience: str


@router.get("/status/apis")
async def api_status() -> dict:
    return settings.api_status()


@router.post("/projects")
async def create_project(payload: ProjectCreate) -> dict:
    project_id = execute(
        """
        INSERT INTO projects(name, niche, audience, status)
        VALUES (?, ?, ?, 'novo')
        """,
        (payload.name.strip(), payload.niche.strip(), payload.audience.strip()),
    )
    project_dir = OUTPUT_ROOT / str(project_id)
    for folder in ["scripts", "audio", "media", "final"]:
        (project_dir / folder).mkdir(parents=True, exist_ok=True)
    return await get_project(project_id)


@router.get("/projects")
async def list_projects() -> list[dict]:
    projects = fetch_all("SELECT * FROM projects ORDER BY created_at DESC")
    for project in projects:
        project["trends"] = read_json("trends", project["id"])
        project["script"] = read_json("scripts", project["id"])
        project["media_config"] = read_json("media_configs", project["id"])
        project["render"] = fetch_one("SELECT * FROM renders WHERE project_id = ?", (project["id"],))
    return projects


@router.get("/projects/{project_id}")
async def get_project(project_id: int) -> dict:
    project = fetch_one("SELECT * FROM projects WHERE id = ?", (project_id,))
    if not project:
        raise HTTPException(status_code=404, detail="Projeto nao encontrado")
    project["trends"] = read_json("trends", project_id)
    project["script"] = read_json("scripts", project_id)
    project["media_config"] = read_json("media_configs", project_id)
    project["render"] = fetch_one("SELECT * FROM renders WHERE project_id = ?", (project_id,))
    return project


@router.delete("/projects/{project_id}")
async def delete_project(project_id: int) -> dict:
    project = fetch_one("SELECT * FROM projects WHERE id = ?", (project_id,))
    if not project:
        raise HTTPException(status_code=404, detail="Projeto nao encontrado")
    execute("DELETE FROM trends WHERE project_id = ?", (project_id,))
    execute("DELETE FROM scripts WHERE project_id = ?", (project_id,))
    execute("DELETE FROM media_configs WHERE project_id = ?", (project_id,))
    execute("DELETE FROM renders WHERE project_id = ?", (project_id,))
    execute("DELETE FROM projects WHERE id = ?", (project_id,))
    project_dir = OUTPUT_ROOT / str(project_id)
    if project_dir.exists():
        shutil.rmtree(project_dir)
    return {"ok": True}


def project_dir(project_id: int) -> Path:
    return OUTPUT_ROOT / str(project_id)


def mark_status(project_id: int, status: str) -> None:
    update_project_status(project_id, status)
