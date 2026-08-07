"""Sincronização e consultas do dicionário persistido."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.db import get_connection, utc_now
from app.servicos.openapi_parser import DEFAULT_SPEC_PATH, parse_openapi, spec_hash

LOGGER = logging.getLogger(__name__)


def sync_dictionary(*, force: bool = False, spec_path: Path = DEFAULT_SPEC_PATH) -> dict[str, Any]:
    """Sincroniza o dicionário quando o SHA-256 do spec mudou."""
    current_hash = spec_hash(spec_path)
    attributes = None
    with get_connection() as connection:
        meta = connection.execute("SELECT * FROM api_spec_meta WHERE id = 1").fetchone()
        if meta and meta["hash_spec"] == current_hash and not force:
            LOGGER.info("Dicionário já sincronizado; hash inalterado.")
            return {"sincronizado": False, "hash_spec": current_hash, "total_atributos": meta["total_atributos"], "sincronizado_em": meta["sincronizado_em"]}
        attributes = parse_openapi(spec_path)
        paths = {attribute.caminho for attribute in attributes}
        connection.execute("BEGIN")
        for attribute in attributes:
            connection.execute(
                """
                INSERT INTO api_atributos(caminho, tipo, enum_valores, descricao, em_array, ativo)
                VALUES (?, ?, ?, ?, ?, 1)
                ON CONFLICT(caminho) DO UPDATE SET
                    tipo=excluded.tipo, enum_valores=excluded.enum_valores,
                    descricao=excluded.descricao, em_array=excluded.em_array, ativo=1
                """,
                (attribute.caminho, attribute.tipo, json.dumps(attribute.enum_valores, ensure_ascii=False) if attribute.enum_valores is not None else None, attribute.descricao, attribute.em_array),
            )
        if paths:
            placeholders = ",".join("?" for _ in paths)
            connection.execute(f"UPDATE api_atributos SET ativo=0 WHERE caminho NOT IN ({placeholders})", tuple(paths))
        else:
            connection.execute("UPDATE api_atributos SET ativo=0")
        timestamp = utc_now()
        connection.execute(
            """
            INSERT INTO api_spec_meta(id, hash_spec, sincronizado_em, total_atributos)
            VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET hash_spec=excluded.hash_spec,
                sincronizado_em=excluded.sincronizado_em,
                total_atributos=excluded.total_atributos
            """,
            (current_hash, timestamp, len(attributes)),
        )
        connection.commit()
        inactive_mappings = connection.execute(
            """
            SELECT d.alias_sql, d.caminho_api FROM de_para d
            LEFT JOIN api_atributos a ON a.caminho = d.caminho_api
            WHERE d.ativo = 1 AND COALESCE(a.ativo, 0) = 0
            """
        ).fetchall()
        for mapping in inactive_mappings:
            LOGGER.warning("De/Para aponta para atributo inativo: %s -> %s", mapping["alias_sql"], mapping["caminho_api"])
    LOGGER.info("Dicionário sincronizado: %s atributos.", len(attributes))
    return {"sincronizado": True, "hash_spec": current_hash, "total_atributos": len(attributes), "sincronizado_em": timestamp}


def dictionary_meta() -> dict[str, Any] | None:
    """Retorna os metadados da última sincronização."""
    with get_connection() as connection:
        row = connection.execute("SELECT hash_spec, sincronizado_em, total_atributos FROM api_spec_meta WHERE id = 1").fetchone()
    return dict(row) if row else None


def search_attributes(filter_text: str = "", limit: int = 200) -> list[dict[str, Any]]:
    """Busca atributos ativos por caminho ou descrição."""
    term = f"%{filter_text.strip()}%"
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT caminho, tipo, enum_valores, descricao, em_array
            FROM api_atributos
            WHERE ativo = 1 AND (caminho LIKE ? COLLATE NOCASE OR COALESCE(descricao, '') LIKE ? COLLATE NOCASE)
            ORDER BY caminho LIMIT ?
            """,
            (term, term, limit),
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["enum_valores"] = json.loads(item["enum_valores"]) if item["enum_valores"] else None
        result.append(item)
    return result
