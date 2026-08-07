"""CRUD e importação do cadastro De/Para."""

from __future__ import annotations

from typing import Any

from app.db import get_connection, utc_now


def _path_info(connection, path: str) -> dict[str, Any] | None:
    row = connection.execute("SELECT caminho, ativo FROM api_atributos WHERE caminho = ?", (path,)).fetchone()
    return dict(row) if row else None


def list_mappings() -> list[dict[str, Any]]:
    """Lista mapeamentos com o status atual do atributo de destino."""
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT d.id, d.alias_sql, d.caminho_api, d.origem, d.ativo, d.criado_em,
                   CASE WHEN a.caminho IS NOT NULL THEN 1 ELSE 0 END AS caminho_existe,
                   COALESCE(a.ativo, 0) AS caminho_ativo
            FROM de_para d LEFT JOIN api_atributos a ON a.caminho = d.caminho_api
            ORDER BY d.alias_sql
            """
        ).fetchall()
    return [dict(row) for row in rows]


def save_mapping(alias: str, path: str, origin: str = "manual", mapping_id: int | None = None) -> dict[str, Any]:
    """Cria ou atualiza um mapeamento após validar o caminho informado."""
    alias, path = alias.strip(), path.strip()
    if not alias or not path:
        raise ValueError("alias_sql e caminho_api são obrigatórios")
    with get_connection() as connection:
        if not _path_info(connection, path):
            raise LookupError("caminho_api não existe no dicionário")
        if mapping_id is None:
            cursor = connection.execute(
                "INSERT INTO de_para(alias_sql, caminho_api, origem, criado_em) VALUES (?, ?, ?, ?)",
                (alias, path, origin, utc_now()),
            )
            mapping_id = cursor.lastrowid
        else:
            connection.execute("UPDATE de_para SET alias_sql = ?, caminho_api = ?, origem = ? WHERE id = ?", (alias, path, origin, mapping_id))
        connection.commit()
        row = connection.execute("SELECT * FROM de_para WHERE id = ?", (mapping_id,)).fetchone()
    return dict(row)


def delete_mapping(mapping_id: int) -> bool:
    """Exclui um mapeamento pelo identificador."""
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM de_para WHERE id = ?", (mapping_id,))
        connection.commit()
    return cursor.rowcount > 0


def import_mappings(items: list[dict[str, Any]]) -> dict[str, int]:
    """Faz merge idempotente de mapeamentos por alias_sql."""
    created = updated = 0
    for item in items:
        alias, path = str(item.get("alias_sql", "")), str(item.get("caminho_api", ""))
        with get_connection() as connection:
            existing = connection.execute("SELECT id FROM de_para WHERE alias_sql = ?", (alias.strip(),)).fetchone()
        if existing:
            save_mapping(alias, path, str(item.get("origem", "manual")), int(existing[0]))
            updated += 1
        else:
            save_mapping(alias, path, str(item.get("origem", "manual")))
            created += 1
    return {"criados": created, "atualizados": updated, "total": created + updated}
