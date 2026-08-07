"""Persistência de envios TaxWeb e seus artefatos locais."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from app.config import Settings, settings
from app.db import get_connection, utc_now
from app.servicos.classificador import classify_response
from app.servicos.taxweb_client import send_payload


def _get_path(data: dict[str, Any], *path: str) -> Any:
    current: Any = data
    for segment in path:
        if not isinstance(current, dict):
            return None
        current = current.get(segment)
    return current


def build_summary(payload: dict[str, Any]) -> dict[str, Any]:
    """Extrai campos leves usados pelo histórico futuro."""
    items = payload.get("itensDocFiscal") if isinstance(payload.get("itensDocFiscal"), list) else []
    first_item = items[0] if items and isinstance(items[0], dict) else {}
    return {
        "natureza": payload.get("naturezaOperacao") or payload.get("natOp"),
        "uf_emit": _get_path(payload, "emitente", "uf"),
        "uf_dest": _get_path(payload, "destinatario", "uf"),
        "itens": len(items),
        "vl_total": payload.get("vlTotal") or _get_path(payload, "total", "vNF"),
        "item_principal": _get_path(first_item, "prodItem", "descricao") or _get_path(first_item, "prodItem", "xProd"),
    }


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def send_and_record(
    payload: dict[str, Any],
    origin: str,
    nf_key: str | None = None,
    sql_version_id: int | None = None,
    settings_value: Settings = settings,
    sender: Callable[[dict[str, Any], Settings], dict[str, Any]] = send_payload,
) -> dict[str, Any]:
    """Grava request/response, envia sequencialmente e registra o teste."""
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO testes(criado_em, origem, sql_versao_id, chave_nf, resumo, payload_arquivo)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (utc_now(), origin, sql_version_id, nf_key, json.dumps(build_summary(payload), ensure_ascii=False), "pendente"),
        )
        test_id = int(cursor.lastrowid)
        payload_name = f"payload_{test_id}.json"
        response_name = f"response_{test_id}.json"
        connection.execute("UPDATE testes SET payload_arquivo = ? WHERE id = ?", (payload_name, test_id))
        connection.commit()
    settings_value.arquivos_dir.mkdir(parents=True, exist_ok=True)
    _write_json(settings_value.arquivos_dir / payload_name, payload)
    result = sender(payload, settings_value)
    body = result["body"]
    _write_json(settings_value.arquivos_dir / response_name, body)
    classification = classify_response(result["http_status"], body)
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE testes SET response_arquivo = ?, http_status = ?, duracao_ms = ?, classificacao = ?
            WHERE id = ?
            """,
            (response_name, result["http_status"], result["duracao_ms"], classification, test_id),
        )
        connection.commit()
        row = connection.execute("SELECT * FROM testes WHERE id = ?", (test_id,)).fetchone()
    return dict(row)
