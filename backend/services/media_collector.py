from __future__ import annotations

from pathlib import Path
from typing import Any

import requests

from .settings import settings


class MediaCollectorService:
    def build_options(self, sections: list[dict[str, Any]]) -> dict[str, Any]:
        scenes = []
        for index, section in enumerate(sections):
            terms = section.get("visual_keywords", []) or [section["title"]]
            options = self._search_media(terms)
            scenes.append(
                {
                    "scene_id": f"scene-{index+1}",
                    "section_id": section["id"],
                    "title": section["title"],
                    "text": section["text"],
                    "visual_keywords": terms,
                    "options": options,
                    "approved": False,
                    "selected_media": options[0] if options else None,
                }
            )

        music = self._music_options()
        return {"voice": {}, "scenes": scenes, "music_options": music}

    def download_selected(self, project_dir: Path, media_config: dict[str, Any]) -> dict[str, Any]:
        media_dir = project_dir / "media"
        media_dir.mkdir(parents=True, exist_ok=True)
        downloaded = []
        for idx, scene in enumerate(media_config.get("scenes", []), start=1):
            selected = scene.get("selected_media")
            if not selected:
                continue
            downloaded.append(
                {
                    "scene_id": scene["scene_id"],
                    "type": selected["type"],
                    "source_url": selected["url"],
                    "local_path": selected["url"],
                    "label": selected["label"],
                }
            )
        return {"items": downloaded}

    def _search_media(self, terms: list[str]) -> list[dict[str, Any]]:
        query = " ".join(terms[:3])
        if settings.pexels_api_key:
            try:
                response = requests.get(
                    "https://api.pexels.com/videos/search",
                    headers={"Authorization": settings.pexels_api_key},
                    params={"query": query, "per_page": 6, "locale": "pt-BR"},
                    timeout=20,
                )
                response.raise_for_status()
                data = response.json().get("videos", [])
                if data:
                    return [
                        {
                            "type": "video",
                            "label": f"Pexels {idx + 1}",
                            "thumbnail": item.get("image"),
                            "url": item["video_files"][0]["link"],
                            "duration": item.get("duration", 8),
                        }
                        for idx, item in enumerate(data[:6])
                    ]
            except Exception:
                pass
        return [
            {
                "type": "image",
                "label": f"Visual {idx + 1}",
                "thumbnail": f"https://picsum.photos/seed/{query}-{idx}/640/360",
                "url": f"https://picsum.photos/seed/{query}-{idx}/1280/720",
                "duration": 8,
            }
            for idx in range(6)
        ]

    def _music_options(self) -> list[dict[str, Any]]:
        if settings.pixabay_api_key:
            try:
                response = requests.get(
                    "https://pixabay.com/api/audio/",
                    params={"key": settings.pixabay_api_key, "q": "instrumental cinematic", "per_page": 5},
                    timeout=20,
                )
                response.raise_for_status()
                hits = response.json().get("hits", [])
                if hits:
                    return [
                        {
                            "id": item["id"],
                            "title": item["tags"],
                            "preview": item["audio"],
                            "duration": item.get("duration", 60),
                        }
                        for item in hits[:5]
                    ]
            except Exception:
                pass
        return [
            {
                "id": idx,
                "title": title,
                "preview": "https://cdn.pixabay.com/download/audio/2022/03/15/audio_c8d9c7595f.mp3?filename=inspiring-cinematic-116199.mp3",
                "duration": 60 + idx * 10,
            }
            for idx, title in enumerate(
                [
                    "Inspiracional suave",
                    "Documental moderno",
                    "Tecnologia minimalista",
                    "Storytelling emocional",
                    "Energia elegante",
                ],
                start=1,
            )
        ]


media_collector_service = MediaCollectorService()
