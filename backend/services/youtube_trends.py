from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

import requests

from .settings import settings
from .utils import title_patterns, top_keywords


class YouTubeTrendsService:
    BASE_URL = "https://www.googleapis.com/youtube/v3"

    def fetch(self, niche: str) -> dict:
        if settings.youtube_api_key:
            try:
                return self._fetch_from_api(niche)
            except Exception as exc:
                return self._fallback(niche, f"Falha na API do YouTube: {exc}")
        return self._fallback(niche, "YOUTUBE_API_KEY nao configurada. Usando dados de demonstracao.")

    def _fetch_from_api(self, niche: str) -> dict:
        published_after = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        search = requests.get(
            f"{self.BASE_URL}/search",
            params={
                "part": "snippet",
                "q": niche,
                "type": "video",
                "maxResults": 10,
                "order": "viewCount",
                "publishedAfter": published_after,
                "regionCode": "BR",
                "relevanceLanguage": "pt",
                "key": settings.youtube_api_key,
            },
            timeout=20,
        )
        search.raise_for_status()
        items = search.json().get("items", [])
        video_ids = [item["id"]["videoId"] for item in items]
        details = requests.get(
            f"{self.BASE_URL}/videos",
            params={
                "part": "snippet,statistics,contentDetails",
                "id": ",".join(video_ids),
                "key": settings.youtube_api_key,
            },
            timeout=20,
        )
        details.raise_for_status()
        videos = []
        for item in details.json().get("items", []):
            snippet = item["snippet"]
            stats = item.get("statistics", {})
            videos.append(
                {
                    "video_id": item["id"],
                    "title": snippet["title"],
                    "description": snippet.get("description", ""),
                    "thumbnail": snippet["thumbnails"].get("high", snippet["thumbnails"]["default"])["url"],
                    "views": int(stats.get("viewCount", 0)),
                    "likes": int(stats.get("likeCount", 0)),
                    "duration": item.get("contentDetails", {}).get("duration", "PT5M"),
                    "url": f"https://www.youtube.com/watch?v={item['id']}",
                    "tags": snippet.get("tags", []),
                }
            )
        return self._build_payload(niche, videos, "live")

    def _fallback(self, niche: str, note: str) -> dict:
        base_titles = [
            f"{niche.title()}: 7 erros que quase todo mundo comete",
            f"Como crescer em {niche} sem gastar muito em 2026",
            f"O metodo simples que mudou meu resultado em {niche}",
            f"3 tendencias de {niche} que podem explodir este ano",
            f"Vale a pena investir tempo em {niche}?",
            f"O guia pratico de {niche} para iniciantes",
            f"Eu testei as maiores promessas de {niche}",
            f"Os bastidores que ninguem conta sobre {niche}",
            f"Como ganhar consistencia em {niche} em 30 dias",
            f"{niche.title()} no Brasil: o que esta mudando agora",
        ]
        videos = []
        for idx, title in enumerate(base_titles, start=1):
            minutes = random.choice([4, 5, 6, 7, 8, 9, 10])
            videos.append(
                {
                    "video_id": f"demo-{idx}",
                    "title": title,
                    "description": f"Video de referencia sobre {niche} com foco em audiencia brasileira.",
                    "thumbnail": f"https://picsum.photos/seed/{niche}-{idx}/640/360",
                    "views": random.randint(50000, 950000),
                    "likes": random.randint(4000, 120000),
                    "duration": f"PT{minutes}M{random.randint(0,59)}S",
                    "url": "https://www.youtube.com",
                    "tags": [niche, "viral", "youtube", "estrategia", "brasil"],
                }
            )
        return self._build_payload(niche, videos, "demo", note)

    def _build_payload(self, niche: str, videos: list[dict], source: str, note: str | None = None) -> dict:
        titles = [video["title"] for video in videos]
        texts = titles + [video.get("description", "") for video in videos]
        durations = [video["duration"] for video in videos]
        trends = [
            f"{niche} para iniciantes",
            f"{niche} 2026",
            f"erros em {niche}",
            f"segredos de {niche}",
            f"como melhorar em {niche}",
        ]
        return {
            "source": source,
            "note": note,
            "videos": videos,
            "insights": {
                "keywords": top_keywords(texts, 14),
                "average_duration": self._average_duration_label(durations),
                "title_patterns": title_patterns(titles),
                "google_trends": trends,
            },
        }

    def _average_duration_label(self, durations: list[str]) -> str:
        total = 0
        for duration in durations:
            minutes = 0
            seconds = 0
            if "M" in duration:
                minutes = int(duration.split("PT")[1].split("M")[0])
            if "S" in duration:
                raw = duration.split("M")[-1] if "M" in duration else duration.split("PT")[1]
                seconds = int(raw.replace("S", ""))
            total += minutes * 60 + seconds
        avg = total // max(len(durations), 1)
        return f"{avg // 60}m {avg % 60:02d}s"
