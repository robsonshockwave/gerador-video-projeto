from __future__ import annotations

import importlib
import os
import subprocess
import sys
import threading
import venv
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"
OUTPUT_DIR = BASE_DIR / "output"
REQUIREMENTS_FILE = BASE_DIR / "requirements.txt"
VENV_DIR = BASE_DIR / ".venv"
VENV_PYTHON = VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

def install_requirements(python_executable: Path) -> None:
    subprocess.check_call([str(python_executable), "-m", "pip", "install", "-r", str(REQUIREMENTS_FILE)])


def missing_dependencies() -> list[str]:
    required_modules = ["fastapi", "uvicorn", "dotenv", "requests", "pydantic", "PIL"]
    missing: list[str] = []
    for module_name in required_modules:
        try:
            importlib.import_module(module_name)
        except ImportError:
            missing.append(module_name)
    return missing


def ensure_dependencies() -> None:
    current_python = Path(sys.executable).resolve()
    if not VENV_PYTHON.exists():
        print("Criando ambiente virtual local em .venv...")
        venv.EnvBuilder(with_pip=True).create(VENV_DIR)
        print("Instalando dependencias iniciais. Isso pode levar alguns minutos...")
        install_requirements(VENV_PYTHON)
        os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), str(BASE_DIR / "main.py")])

    if current_python != VENV_PYTHON.resolve():
        os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), str(BASE_DIR / "main.py")])

    missing = missing_dependencies()
    if missing:
        print("Atualizando dependencias do ambiente local...")
        install_requirements(VENV_PYTHON)


ensure_dependencies()

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from database import init_db
from backend.routes.media import router as media_router
from backend.routes.projects import router as projects_router
from backend.routes.render import router as render_router
from backend.routes.script import router as script_router
from backend.routes.trends import router as trends_router
from backend.services.realtime import websocket_router


def create_app() -> FastAPI:
    init_db()

    app = FastAPI(
        title="Video Generator Local",
        description="Pipeline local para criar videos automatizados com FastAPI",
        version="1.0.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(projects_router, prefix="/api")
    app.include_router(trends_router, prefix="/api")
    app.include_router(script_router, prefix="/api")
    app.include_router(media_router, prefix="/api")
    app.include_router(render_router, prefix="/api")
    app.include_router(websocket_router)

    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")
    app.mount("/output", StaticFiles(directory=OUTPUT_DIR), name="output")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "index.html")

    @app.get("/tendencias/{project_id}")
    async def tendencias_page(project_id: int) -> FileResponse:
        return FileResponse(FRONTEND_DIR / "tendencias.html")

    @app.get("/roteiro/{project_id}")
    async def roteiro_page(project_id: int) -> FileResponse:
        return FileResponse(FRONTEND_DIR / "roteiro.html")

    @app.get("/midia/{project_id}")
    async def media_page(project_id: int) -> FileResponse:
        return FileResponse(FRONTEND_DIR / "midia.html")

    @app.get("/preview/{project_id}")
    async def preview_page(project_id: int) -> FileResponse:
        return FileResponse(FRONTEND_DIR / "preview.html")

    @app.get("/render/{project_id}")
    async def render_page(project_id: int) -> FileResponse:
        return FileResponse(FRONTEND_DIR / "render.html")

    return app


app = create_app()


if __name__ == "__main__":
    threading.Timer(1.2, lambda: webbrowser.open("http://localhost:8000")).start()
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
