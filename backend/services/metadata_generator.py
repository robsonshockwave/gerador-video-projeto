from __future__ import annotations

from typing import Any

from .script_generator import script_generator_service


class MetadataGeneratorService:
    def generate(self, project: dict[str, Any], script_data: dict[str, Any]) -> dict[str, Any]:
        return script_generator_service.generate_metadata(script_data, project)


metadata_generator_service = MetadataGeneratorService()
