"""Cliente Oracle thin com guard-rails para execução de consultas."""

from __future__ import annotations

import re
from typing import Any

from app.config import Settings, settings

CONNECT_TIMEOUT_SECONDS = 10
EXECUTION_TIMEOUT_MS = 120_000


class OracleNotConfiguredError(RuntimeError):
    """Indica que a conexão Oracle não foi configurada."""


class UnsafeQueryError(ValueError):
    """Indica uma query que viola os guard-rails de leitura."""


def validate_read_only_query(query: str) -> str:
    """Aceita apenas SELECT/WITH único, removendo ponto e vírgula final opcional."""
    normalized = query.strip()
    if normalized.endswith(";"):
        normalized = normalized[:-1].rstrip()
    if not normalized or ";" in normalized:
        raise UnsafeQueryError("A query deve conter somente um statement, sem ponto e vírgula interno.")
    statement = re.sub(r"^(?:\s*--[^\n]*\n|\s*/\*[\s\S]*?\*/\s*)*", "", normalized).lstrip()
    if not re.match(r"^(SELECT|WITH)\b", statement, re.IGNORECASE):
        raise UnsafeQueryError("Apenas queries SELECT ou WITH são permitidas.")
    return normalized


def _connection(settings_value: Settings = settings) -> Any:
    if not settings_value.oracle_configured:
        raise OracleNotConfiguredError("Oracle não configurado. Preencha as variáveis ORACLE_* no .env.")
    try:
        import oracledb
    except ModuleNotFoundError as error:
        raise RuntimeError("Dependência oracledb não instalada. Execute pip install -r requirements.txt.") from error
    dsn = oracledb.makedsn(settings_value.oracle_host, settings_value.oracle_port, service_name=settings_value.oracle_dbname)
    connection = oracledb.connect(user=settings_value.oracle_user, password=settings_value.oracle_password, dsn=dsn, tcp_connect_timeout=CONNECT_TIMEOUT_SECONDS)
    connection.call_timeout = EXECUTION_TIMEOUT_MS
    return connection


def ping(settings_value: Settings = settings) -> dict[str, object]:
    """Testa a conexão Oracle sem expor informações sensíveis."""
    if not settings_value.oracle_configured:
        return {"configurado": False, "conectado": False, "detalhe": "Oracle não configurado."}
    with _connection(settings_value) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM dual")
            cursor.fetchone()
    return {"configurado": True, "conectado": True, "detalhe": "Conexão Oracle disponível."}


def execute_query(query: str, settings_value: Settings = settings) -> tuple[list[str], list[tuple[Any, ...]]]:
    """Executa uma query de leitura e retorna nomes de colunas e linhas."""
    safe_query = validate_read_only_query(query)
    with _connection(settings_value) as connection:
        with connection.cursor() as cursor:
            cursor.execute(safe_query)
            columns = [column[0] for column in cursor.description]
            rows = cursor.fetchall()
    return columns, rows
