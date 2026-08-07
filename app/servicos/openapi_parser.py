"""Parser do schema DocFiscal do OpenAPI TaxWeb."""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger(__name__)
ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SPEC_PATH = ROOT_DIR / "referencia" / "openapi_taxgateway.json"
MAX_DEPTH = 6
# Subtrees que aparecem no schema de resposta, mas não pertencem ao payload
# Sovos/DocFiscal usado para validação de aliases e montagem de request.
SUBTREES_EXCLUIDOS = ("NFe",)


@dataclass(frozen=True)
class ApiAttribute:
    """Uma propriedade folha do schema DocFiscal."""

    caminho: str
    tipo: str
    enum_valores: list[Any] | None = None
    descricao: str | None = None
    em_array: int = 0


def spec_hash(spec_path: Path = DEFAULT_SPEC_PATH) -> str:
    """Calcula o SHA-256 do arquivo OpenAPI."""
    return hashlib.sha256(spec_path.read_bytes()).hexdigest()


def _ref_name(ref: str) -> str:
    return ref.rsplit("/", 1)[-1]


def _scalar_type(schema: dict[str, Any]) -> str:
    schema_type = schema.get("type")
    if schema_type:
        return str(schema_type)
    if "enum" in schema:
        return "string"
    if "allOf" in schema or "oneOf" in schema or "anyOf" in schema:
        return "object"
    return "string"


def _is_excluded(path: str) -> bool:
    """Verifica se o caminho está dentro de um subtree excluído."""
    return any(path == prefix or path.startswith(f"{prefix}.") for prefix in SUBTREES_EXCLUIDOS)


def parse_openapi(spec_path: Path = DEFAULT_SPEC_PATH) -> list[ApiAttribute]:
    """Expande DocFiscal e retorna caminhos folha em ordem determinística."""
    document = json.loads(spec_path.read_text(encoding="utf-8"))
    schemas = document.get("components", {}).get("schemas", {})
    root = schemas.get("DocFiscal")
    if not isinstance(root, dict):
        raise ValueError("Schema components/schemas/DocFiscal não encontrado")

    result: dict[str, ApiAttribute] = {}

    def walk(schema: dict[str, Any], path: str, in_array: bool, depth: int, refs: tuple[str, ...]) -> None:
        if _is_excluded(path) or schema.get("writeOnly") is True:
            return
        if depth > MAX_DEPTH:
            LOGGER.debug("Profundidade máxima atingida em %s", path)
            return
        if "$ref" in schema:
            name = _ref_name(str(schema["$ref"]))
            if name in refs:
                LOGGER.debug("Ciclo ignorado em %s -> %s", path, name)
                return
            target = schemas.get(name)
            if isinstance(target, dict):
                walk(target, path, in_array, depth, (*refs, name))
            return
        if schema.get("type") == "array":
            items = schema.get("items")
            if isinstance(items, dict):
                if items.get("type") in {"object", None} or "$ref" in items:
                    walk(items, path, True, depth, refs)
                else:
                    add_leaf(schema, path, True)
            return
        properties = schema.get("properties")
        if isinstance(properties, dict):
            for name in sorted(properties):
                child_path = f"{path}.{name}" if path else name
                walk(properties[name], child_path, in_array, depth + 1, refs)
            return
        if path:
            add_leaf(schema, path, in_array)

    def add_leaf(schema: dict[str, Any], path: str, in_array: bool) -> None:
        result[path] = ApiAttribute(
            caminho=path,
            tipo=_scalar_type(schema),
            enum_valores=schema.get("enum"),
            descricao=schema.get("description"),
            em_array=int(in_array),
        )

    walk(root, "", False, 0, ("DocFiscal",))
    return [result[path] for path in sorted(result)]


def attributes_as_dicts(attributes: list[ApiAttribute]) -> list[dict[str, Any]]:
    """Converte atributos tipados para resposta JSON."""
    return [asdict(attribute) for attribute in attributes]
