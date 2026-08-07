"""Persistência das versões do editor SQL."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.db import get_connection, utc_now

ROOT_DIR = Path(__file__).resolve().parents[2]
SEED_PATH = ROOT_DIR / "referencia" / "consulta_vendas.sql"


def ensure_seed() -> None:
    """Importa a consulta de referência na primeira inicialização."""
    with get_connection() as connection:
        if connection.execute("SELECT 1 FROM sql_versoes LIMIT 1").fetchone():
            return
        connection.execute(
            "INSERT INTO sql_versoes(nome, descricao, conteudo, criado_em) VALUES (?, ?, ?, ?)",
            ("v1 - original", "Query inicial fornecida pela referência do projeto.", SEED_PATH.read_text(encoding="utf-8"), utc_now()),
        )
        connection.commit()


def list_versions() -> list[dict[str, Any]]:
    """Lista versões resumidas, da mais recente para a mais antiga."""
    with get_connection() as connection:
        rows = connection.execute("SELECT id, nome, descricao, criado_em FROM sql_versoes ORDER BY id DESC").fetchall()
    return [dict(row) for row in rows]


def get_version(version_id: int) -> dict[str, Any] | None:
    """Obtém uma versão completa pelo identificador."""
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM sql_versoes WHERE id = ?", (version_id,)).fetchone()
    return dict(row) if row else None


def create_version(name: str, content: str, description: str | None = None) -> dict[str, Any]:
    """Cria uma versão nomeada do SQL."""
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO sql_versoes(nome, descricao, conteudo, criado_em) VALUES (?, ?, ?, ?)",
            (name.strip(), description.strip() if description else None, content, utc_now()),
        )
        connection.commit()
        version_id = cursor.lastrowid
    return get_version(int(version_id))  # type: ignore[arg-type]
