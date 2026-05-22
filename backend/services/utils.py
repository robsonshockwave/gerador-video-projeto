from __future__ import annotations

import math
import re
from collections import Counter


def estimate_seconds(text: str, words_per_minute: int = 145) -> int:
    words = max(len(re.findall(r"\w+", text, re.UNICODE)), 1)
    return max(8, math.ceil(words / words_per_minute * 60))


def top_keywords(texts: list[str], limit: int = 12) -> list[dict[str, int]]:
    stopwords = {
        "de",
        "da",
        "do",
        "das",
        "dos",
        "a",
        "o",
        "e",
        "em",
        "para",
        "com",
        "por",
        "que",
        "um",
        "uma",
        "como",
        "na",
        "no",
        "os",
        "as",
        "se",
    }
    counter: Counter[str] = Counter()
    for text in texts:
        tokens = re.findall(r"[A-Za-zÀ-ÿ0-9]+", text.lower())
        counter.update(token for token in tokens if len(token) > 3 and token not in stopwords)
    return [{"text": word, "count": count} for word, count in counter.most_common(limit)]


def title_patterns(titles: list[str]) -> list[str]:
    patterns = []
    for title in titles:
        if "?" in title:
            patterns.append("Pergunta provocativa")
        if any(char.isdigit() for char in title):
            patterns.append("Titulo com numeros")
        if ":" in title:
            patterns.append("Titulo com promessa apos dois pontos")
        if len(title.split()) <= 8:
            patterns.append("Titulo curto e direto")
    return list(dict.fromkeys(patterns))[:5]
