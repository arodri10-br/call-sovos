"""Persistência de envios TaxWeb e seus artefatos locais."""

from __future__ import annotations

import json
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any, Callable
from zipfile import ZIP_DEFLATED, ZipFile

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
    raw_data: Any = None,
    observation: str | None = None,
) -> dict[str, Any]:
    """Grava request/response, envia sequencialmente e registra o teste."""
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO testes(criado_em, origem, sql_versao_id, chave_nf, resumo, payload_arquivo, observacao)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (utc_now(), origin, sql_version_id, nf_key, json.dumps(build_summary(payload), ensure_ascii=False), "pendente", observation),
        )
        test_id = int(cursor.lastrowid)
        payload_name = f"payload_{test_id}.json"
        response_name = f"response_{test_id}.json"
        connection.execute("UPDATE testes SET payload_arquivo = ? WHERE id = ?", (payload_name, test_id))
        connection.commit()
    settings_value.arquivos_dir.mkdir(parents=True, exist_ok=True)
    _write_json(settings_value.arquivos_dir / payload_name, payload)
    if raw_data is not None:
        _write_json(settings_value.arquivos_dir / f"raw_{test_id}.json", raw_data)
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


def _read_json(path: Path) -> Any | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def list_tests() -> list[dict[str, Any]]:
    """Lista o histórico com resumo desnormalizado para o grid."""
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT t.*, v.nome AS sql_versao_nome
            FROM testes t LEFT JOIN sql_versoes v ON v.id = t.sql_versao_id
            ORDER BY t.id DESC
            """
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["resumo"] = json.loads(item["resumo"]) if item["resumo"] else {}
        result.append(item)
    return result


def get_test_detail(test_id: int, files_dir: Path = settings.arquivos_dir) -> dict[str, Any] | None:
    """Obtém o registro com payload, response e dados brutos armazenados."""
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT t.*, v.nome AS sql_versao_nome
            FROM testes t LEFT JOIN sql_versoes v ON v.id = t.sql_versao_id WHERE t.id = ?
            """,
            (test_id,),
        ).fetchone()
    if not row:
        return None
    item = dict(row)
    item["resumo"] = json.loads(item["resumo"]) if item["resumo"] else {}
    item["payload"] = _read_json(files_dir / Path(item["payload_arquivo"]).name)
    item["response"] = _read_json(files_dir / Path(item["response_arquivo"]).name) if item["response_arquivo"] else None
    item["dados_brutos"] = _read_json(files_dir / f"raw_{test_id}.json")
    return item


def update_test(test_id: int, classification: str | None = None, observation: str | None = None) -> dict[str, Any] | None:
    """Aplica classificação manual e/ou observação a um teste existente."""
    if classification not in {None, "sucesso", "erro"}:
        raise ValueError("classificacao deve ser sucesso ou erro")
    with get_connection() as connection:
        if classification is not None:
            connection.execute("UPDATE testes SET classificacao = ?, classificacao_origem = 'manual' WHERE id = ?", (classification, test_id))
        if observation is not None:
            connection.execute("UPDATE testes SET observacao = ? WHERE id = ?", (observation, test_id))
        connection.commit()
    return get_test_detail(test_id)


def get_file_path(test_id: int, file_type: str, files_dir: Path = settings.arquivos_dir) -> Path | None:
    """Resolve com segurança o arquivo payload ou response de um teste."""
    detail = get_test_detail(test_id, files_dir)
    if not detail or file_type not in {"payload", "response"}:
        return None
    filename = detail["payload_arquivo"] if file_type == "payload" else detail["response_arquivo"]
    if not filename:
        return None
    path = files_dir / Path(filename).name
    return path if path.exists() else None


def build_zip(test_ids: list[int], files_dir: Path = settings.arquivos_dir) -> tuple[str, bytes]:
    """Cria zip com todos os artefatos disponíveis dos testes selecionados."""
    archive = BytesIO()
    with ZipFile(archive, "w", ZIP_DEFLATED) as zip_file:
        for test_id in test_ids:
            detail = get_test_detail(test_id, files_dir)
            if not detail:
                continue
            candidates = [detail["payload_arquivo"], detail["response_arquivo"], f"raw_{test_id}.json"]
            for filename in candidates:
                if not filename:
                    continue
                path = files_dir / Path(filename).name
                if path.exists():
                    zip_file.write(path, arcname=f"teste_{test_id}/{path.name}")
    return f"callSovos_testes_{date.today().isoformat()}.zip", archive.getvalue()
