from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException

from database import append_render_log, fetch_one, read_json, set_render_state, update_project_status
from backend.routes.projects import project_dir
from backend.services.media_collector import media_collector_service
from backend.services.metadata_generator import metadata_generator_service
from backend.services.realtime import hub
from backend.services.video_editor import video_editor_service

router = APIRouter()


@router.get("/projects/{project_id}/preview-data")
async def preview_data(project_id: int) -> dict:
    project = fetch_one("SELECT * FROM projects WHERE id = ?", (project_id,))
    script_data = read_json("scripts", project_id)
    media_data = read_json("media_configs", project_id)
    if not project or not script_data or not media_data:
        raise HTTPException(status_code=400, detail="Projeto incompleto para preview")
    return {
        "project": project,
        "script": script_data,
        "media": media_data,
    }


@router.get("/projects/{project_id}/render")
async def render_status(project_id: int) -> dict:
    data = fetch_one("SELECT * FROM renders WHERE project_id = ?", (project_id,))
    if not data:
        return {"status": "idle", "progress": 0, "logs": []}
    data["logs"] = json.loads(data["logs"]) if data.get("logs") else []
    data["metadata"] = json.loads(data["metadata"]) if data.get("metadata") else None
    return data


@router.post("/projects/{project_id}/render/start")
async def start_render(project_id: int) -> dict:
    project = fetch_one("SELECT * FROM projects WHERE id = ?", (project_id,))
    script_data = read_json("scripts", project_id)
    media_data = read_json("media_configs", project_id)
    if not project or not script_data or not media_data:
        raise HTTPException(status_code=400, detail="Finalize roteiro e midia antes de renderizar")

    worker = threading.Thread(
        target=_run_render_pipeline,
        args=(project_id, project, script_data, media_data),
        daemon=True,
    )
    worker.start()
    return {"ok": True}


def _emit(project_id: int, event: str, payload: dict) -> None:
    hub.send_threadsafe(f"project:{project_id}", {"event": event, **payload})


def _log(project_id: int, line: str, progress: float, eta: int | None = None) -> None:
    append_render_log(project_id, line)
    set_render_state(project_id, status="processing", progress=progress, eta_seconds=eta)
    _emit(project_id, "render_log", {"line": line, "progress": progress, "eta_seconds": eta})


def _run_render_pipeline(project_id: int, project: dict, script_data: dict, media_data: dict) -> None:
    try:
        set_render_state(project_id, status="processing", progress=2, eta_seconds=180)
        update_project_status(project_id, "renderizando")
        _log(project_id, "Gerando audio da narracao...", 10, 160)
        time.sleep(0.5)

        _log(project_id, "Baixando clipes e imagens selecionados...", 25, 140)
        media_assets = media_collector_service.download_selected(project_dir(project_id), media_data)
        media_data["downloaded_assets"] = media_assets["items"]
        time.sleep(0.5)

        _log(project_id, "Montando cenas e timeline...", 45, 120)
        time.sleep(0.5)

        _log(project_id, "Adicionando legendas e titulos...", 60, 90)
        time.sleep(0.5)

        _log(project_id, "Mixando trilha sonora...", 75, 60)
        time.sleep(0.5)

        _log(project_id, "Exportando video final...", 88, 40)
        output_file = video_editor_service.render(project_dir(project_id), project, script_data, media_data)

        metadata = metadata_generator_service.generate(project, script_data)
        output_relative = f"output/{Path(output_file).relative_to(project_dir(project_id).parents[1]).as_posix()}"
        set_render_state(
            project_id,
            status="completed",
            progress=100,
            eta_seconds=0,
            output_video=output_relative,
            metadata=metadata,
        )
        update_project_status(project_id, "concluido")
        _emit(
            project_id,
            "render_complete",
            {
                "progress": 100,
                "output_video": "/" + output_relative,
                "metadata": metadata,
            },
        )
    except Exception as exc:
        set_render_state(project_id, status="failed", progress=100, eta_seconds=0)
        append_render_log(project_id, f"Erro: {exc}")
        update_project_status(project_id, "erro")
        _emit(project_id, "render_error", {"message": str(exc)})
