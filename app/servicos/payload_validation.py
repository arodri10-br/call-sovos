"""Validação leve de tipos para o payload manual."""

from __future__ import annotations

from typing import Any


def validate_payload_types(payload: dict[str, Any], attributes: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    """Retorna avisos para valores divergentes dos tipos do dicionário."""
    warnings: list[dict[str, str]] = []

    def visit(value: Any, path: str) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                visit(child, f"{path}.{key}" if path else key)
            return
        if isinstance(value, list):
            for child in value:
                visit(child, path)
            return
        expected = attributes.get(path, {}).get("tipo")
        actual = "boolean" if isinstance(value, bool) else "number" if isinstance(value, (int, float)) else "string" if isinstance(value, str) else type(value).__name__
        if expected in {"number", "integer"} and actual != "number":
            warnings.append({"caminho": path, "esperado": str(expected), "recebido": actual})
        elif expected == "boolean" and actual != "boolean":
            warnings.append({"caminho": path, "esperado": str(expected), "recebido": actual})
        elif expected == "string" and actual != "string":
            warnings.append({"caminho": path, "esperado": str(expected), "recebido": actual})

    visit(payload, "")
    return warnings
