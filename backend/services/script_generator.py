from __future__ import annotations

import json
import textwrap
from typing import Any

from .settings import settings
from .utils import estimate_seconds


class ScriptGeneratorService:
    def generate_script(self, project: dict[str, Any], trends: dict[str, Any], options: dict[str, Any]) -> dict[str, Any]:
        if settings.anthropic_api_key:
            try:
                return self._generate_with_claude(project, trends, options)
            except Exception as exc:
                return self._fallback_script(project, trends, options, f"Falha na Anthropic: {exc}")
        return self._fallback_script(project, trends, options, "ANTHROPIC_API_KEY nao configurada. Usando geracao local.")

    def improve_section(self, section: dict[str, Any], instruction: str) -> dict[str, Any]:
        improved_text = (
            f"{section['text']}\n\nAjuste solicitado: {instruction}.\n"
            "Reescreva este trecho com mais tensao narrativa, linguagem conversacional e uma micro-promessa para a proxima parte."
        )
        section["text"] = improved_text.strip()
        section["estimated_seconds"] = estimate_seconds(section["text"])
        return section

    def generate_metadata(self, script_data: dict[str, Any], project: dict[str, Any]) -> dict[str, Any]:
        keywords = [item["text"] for item in script_data.get("trend_keywords", [])[:5]]
        timeline = []
        current = 0
        for section in script_data["sections"]:
            mm = current // 60
            ss = current % 60
            timeline.append(f"{mm:02d}:{ss:02d} {section['title']}")
            current += section["estimated_seconds"]
        return {
            "title": f"{project['name']}: {project['niche'].title()} com foco em resultado real",
            "description": "Video criado automaticamente.\n\n" + "\n".join(timeline),
            "tags": keywords + [project["niche"], "youtube brasil", "video automatizado", "conteudo"],
            "thumbnail_suggestion": f"Rosto com expressao forte + texto curto destacando {project['niche']}",
            "best_post_time": "19:00 a 21:00 (audiencia brasileira)",
        }

    def _generate_with_claude(self, project: dict[str, Any], trends: dict[str, Any], options: dict[str, Any]) -> dict[str, Any]:
        from anthropic import Anthropic

        client = Anthropic(api_key=settings.anthropic_api_key)
        prompt = textwrap.dedent(
            f"""
            Gere um roteiro em JSON para YouTube em pt-BR.
            Projeto: {project['name']}
            Nicho: {project['niche']}
            Publico: {project['audience']}
            Duracao alvo: {options['target_minutes']} minutos
            Tom: {options['tone']}
            Abertura: {options['opening_style']}
            Tendencias: {json.dumps(trends['insights'], ensure_ascii=False)}

            Responda APENAS em JSON com o formato:
            {{
              "sections": [
                {{
                  "id": "abertura",
                  "title": "Abertura",
                  "text": "...",
                  "estimated_seconds": 20,
                  "visual_keywords": ["..."],
                  "retention_flags": ["hook", "open_loop"]
                }}
              ]
            }}
            """
        ).strip()
        msg = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=4000,
            temperature=0.7,
            messages=[{"role": "user", "content": prompt}],
        )
        payload = json.loads(msg.content[0].text)
        payload["source"] = "live"
        payload["note"] = None
        payload["trend_keywords"] = trends["insights"].get("keywords", [])
        return payload

    def _fallback_script(
        self,
        project: dict[str, Any],
        trends: dict[str, Any],
        options: dict[str, Any],
        note: str,
    ) -> dict[str, Any]:
        niche = project["niche"]
        audience = project["audience"]
        keywords = [item["text"] for item in trends["insights"].get("keywords", [])[:8]]
        sections = [
            {
                "id": "abertura",
                "title": "Abertura",
                "text": f"Se eu te dissesse que a maior parte das pessoas em {niche} esta focando na coisa errada, voce mudaria sua estrategia hoje? Nos proximos minutos eu vou te mostrar o que esta funcionando agora para {audience}.",
                "visual_keywords": keywords[:3] or [niche, "urgencia", "resultado"],
                "retention_flags": ["hook", "open_loop"],
            },
            {
                "id": "gancho",
                "title": "Gancho",
                "text": f"O problema e que muita gente copia formatos prontos sem perceber por que alguns videos disparam e outros morrem cedo. A boa noticia e que existe um padrao claro nas tendencias de {niche}, e eu vou destrinchar isso em blocos simples.",
                "visual_keywords": keywords[1:4] or [niche, "analise", "youtube"],
                "retention_flags": ["problem", "promise"],
            },
            {
                "id": "bloco-1",
                "title": "Bloco 1",
                "text": f"Primeiro, os titulos que mais performam em {niche} fazem uma promessa especifica e puxam curiosidade logo no inicio. Em vez de falar genericamente, eles mostram uma transformacao concreta. E daqui a pouco eu vou te mostrar o elemento que mais segura a retencao.",
                "visual_keywords": keywords[2:5] or [niche, "titulos", "promessa"],
                "retention_flags": ["pattern_interrupt", "open_loop"],
            },
            {
                "id": "cta",
                "title": "CTA Intermediario",
                "text": "Se esse tipo de breakdown esta te ajudando, salva este video agora porque a proxima parte costuma ser a que mais gera ideia pratica para roteiro e edicao.",
                "visual_keywords": ["engajamento", "salvar", "youtube"],
                "retention_flags": ["cta"],
            },
            {
                "id": "bloco-2",
                "title": "Bloco 2",
                "text": f"Agora entra a parte que quase ninguem faz: inserir uma historia curta ou um caso real para transformar informacao em tensao narrativa. Quando voce liga dado, contexto e consequencia, o publico continua assistindo porque quer ver onde aquilo vai dar.",
                "visual_keywords": keywords[3:6] or [niche, "storytelling", "dados"],
                "retention_flags": ["story", "data"],
            },
            {
                "id": "bloco-3",
                "title": "Bloco 3",
                "text": f"Outro padrao forte e a mudanca de ritmo a cada sessenta a noventa segundos. Isso pode ser uma pergunta, um grafico, um exemplo absurdo ou uma quebra de expectativa. Esse detalhe parece pequeno, mas costuma separar videos mornos de videos memoraveis.",
                "visual_keywords": keywords[4:7] or [niche, "ritmo", "retencao"],
                "retention_flags": ["pattern_interrupt"],
            },
            {
                "id": "conclusao",
                "title": "Conclusao",
                "text": f"Resumindo: promessa clara, curiosidade bem distribuida, historia curta, dado marcante e ritmo intencional. Qual dessas tecnicas voce vai aplicar primeiro no seu proximo video sobre {niche}? E no proximo conteudo eu posso te mostrar como transformar isso em thumbnail e descricao.",
                "visual_keywords": keywords[5:8] or [niche, "conclusao", "comentarios"],
                "retention_flags": ["recap", "cta_comments", "teaser"],
            },
        ]
        for section in sections:
            section["estimated_seconds"] = estimate_seconds(section["text"])
        return {
            "source": "demo",
            "note": note,
            "trend_keywords": trends["insights"].get("keywords", []),
            "sections": sections,
        }


script_generator_service = ScriptGeneratorService()
