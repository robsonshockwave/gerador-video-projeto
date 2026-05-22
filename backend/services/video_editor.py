from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


class VideoEditorService:
    def render(self, project_dir: Path, project: dict[str, Any], script_data: dict[str, Any], media_config: dict[str, Any]) -> str:
        final_dir = project_dir / "final"
        final_dir.mkdir(parents=True, exist_ok=True)
        output_file = final_dir / "video_final.mp4"

        try:
            from moviepy import AudioFileClip, CompositeAudioClip, ImageClip, concatenate_videoclips
        except Exception:
            output_file.write_bytes(b"")
            return str(output_file)

        clips = []
        for scene, section in zip(media_config.get("scenes", []), script_data.get("sections", [])):
            duration = max(section.get("estimated_seconds", 8), 8)
            image_path = self._prepare_image(scene.get("selected_media"), final_dir, scene["scene_id"], section["title"])
            clip = ImageClip(str(image_path), duration=duration).resized((1280, 720))
            clip = clip.with_effects([])
            clips.append(clip)

        if not clips:
            placeholder = self._prepare_image(None, final_dir, "placeholder", project["name"])
            clips = [ImageClip(str(placeholder), duration=10).resized((1280, 720))]

        video = concatenate_videoclips(clips, method="compose", padding=-0.3)

        narration_rel = media_config.get("voice", {}).get("narration_path")
        if narration_rel:
            narration_path = project_dir.parents[1] / narration_rel
            if narration_path.exists() and narration_path.stat().st_size > 0:
                narration = AudioFileClip(str(narration_path))
                audio_layers = [narration]
                selected_music = media_config.get("music_selected")
                if selected_music and selected_music.get("preview", "").startswith("http"):
                    pass
                video = video.with_audio(CompositeAudioClip(audio_layers))

        video.write_videofile(str(output_file), fps=24, codec="libx264", audio_codec="aac", logger=None)
        return str(output_file)

    def _prepare_image(self, selected_media: dict[str, Any] | None, target_dir: Path, scene_id: str, title: str) -> Path:
        image_path = target_dir / f"{scene_id}.png"
        if selected_media and selected_media.get("url", "").startswith("http"):
            try:
                import requests

                response = requests.get(selected_media["url"], timeout=20)
                response.raise_for_status()
                image_path.write_bytes(response.content)
                img = Image.open(image_path).convert("RGB").resize((1280, 720))
                draw = ImageDraw.Draw(img)
                draw.rounded_rectangle((80, 560, 1200, 680), radius=24, fill=(0, 0, 0, 160))
                draw.text((130, 600), title, fill=(255, 255, 255))
                img.save(image_path)
                return image_path
            except Exception:
                pass

        img = Image.new("RGB", (1280, 720), color=(17, 24, 39))
        draw = ImageDraw.Draw(img)
        title = title or (selected_media or {}).get("label", "Cena")
        subtitle = "Preview local gerado automaticamente"
        draw.rounded_rectangle((80, 120, 1200, 600), radius=24, fill=(31, 41, 55))
        draw.text((140, 220), title, fill=(255, 255, 255))
        draw.text((140, 300), subtitle, fill=(148, 163, 184))
        for i in range(5):
            x = 180 + i * 180
            h = 120 + int(math.sin(i) * 40)
            draw.rectangle((x, 500 - h, x + 80, 500), fill=(99, 102, 241))
        img.save(image_path)
        return image_path


video_editor_service = VideoEditorService()
