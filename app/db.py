"""Conexão SQLite e migrações versionadas."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from app.config import ROOT_DIR

DB_PATH = ROOT_DIR / "callsovos.db"


def get_connection() -> sqlite3.Connection:
    """Abre uma conexão SQLite configurada para retornar linhas nomeadas."""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def migrate(connection: sqlite3.Connection | None = None) -> None:
    """Aplica todas as migrações pendentes do banco local."""
    owns_connection = connection is None
    connection = connection or get_connection()
    try:
        connection.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY)")
        current = connection.execute("SELECT COALESCE(MAX(version), 0) FROM schema_version").fetchone()[0]
        if current < 1:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS sql_versoes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL,
                    descricao TEXT,
                    conteudo TEXT NOT NULL,
                    criado_em TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS api_atributos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    caminho TEXT NOT NULL UNIQUE,
                    tipo TEXT NOT NULL,
                    enum_valores TEXT,
                    descricao TEXT,
                    em_array INTEGER NOT NULL DEFAULT 0,
                    ativo INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS api_spec_meta (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    hash_spec TEXT NOT NULL,
                    sincronizado_em TEXT NOT NULL,
                    total_atributos INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS de_para (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alias_sql TEXT NOT NULL UNIQUE,
                    caminho_api TEXT NOT NULL,
                    origem TEXT NOT NULL DEFAULT 'manual',
                    ativo INTEGER NOT NULL DEFAULT 1,
                    criado_em TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS testes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    criado_em TEXT NOT NULL,
                    endpoint TEXT NOT NULL DEFAULT 'calctaxes',
                    origem TEXT NOT NULL,
                    sql_versao_id INTEGER REFERENCES sql_versoes(id),
                    chave_nf TEXT,
                    resumo TEXT,
                    payload_arquivo TEXT NOT NULL,
                    response_arquivo TEXT,
                    http_status INTEGER,
                    duracao_ms INTEGER,
                    classificacao TEXT NOT NULL DEFAULT 'pendente',
                    classificacao_origem TEXT NOT NULL DEFAULT 'auto',
                    observacao TEXT
                );
                INSERT INTO schema_version(version) VALUES (1);
                """
            )
        connection.commit()
    finally:
        if owns_connection:
            connection.close()


def table_counts() -> dict[str, int]:
    """Retorna a quantidade de registros de cada tabela da aplicação."""
    tables = ("sql_versoes", "api_atributos", "api_spec_meta", "de_para", "testes")
    with get_connection() as connection:
        return {
            table: int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in tables
        }


def utc_now() -> str:
    """Retorna o instante atual em ISO 8601 UTC."""
    return datetime.now(timezone.utc).isoformat()
