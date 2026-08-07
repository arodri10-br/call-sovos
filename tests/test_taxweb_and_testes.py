"""Testes da classificação, cliente TaxWeb e persistência dos envios."""

from __future__ import annotations

import json

import httpx
import pytest

from app import db
from app.config import Settings
from app.db import migrate
from app.servicos.classificador import classify_response
from app.servicos.taxweb_client import send_payload
from app.servicos.testes import send_and_record


def test_classificador_cobre_respostas_de_sucesso_e_erro() -> None:
    assert classify_response(200, {"calcSituacao": "OK"}) == "sucesso"
    assert classify_response(200, {"mensagens": [{"texto": "ERRO de regra"}]}) == "erro"
    assert classify_response(500, {"calcSituacao": "OK"}) == "erro"
    assert classify_response(None, {"erro_local": "timeout"}) == "erro"
    assert classify_response(200, "não é json") == "erro"


def test_timeout_retorna_erro_local(monkeypatch, tmp_path) -> None:
    class FailingClient:
        def __enter__(self):
            raise httpx.ReadTimeout("tempo esgotado")

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(httpx, "Client", lambda **kwargs: FailingClient())
    settings = Settings("u", "p", "h", 1521, "db", "token", "https://taxweb", 10, 8000, tmp_path)
    result = send_payload({"emitente": {}}, settings)
    assert result["http_status"] is None
    assert "erro_local" in result["body"]


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    migrate()
    return tmp_path


def test_gravacao_de_arquivos_e_registro(isolated_database) -> None:
    settings = Settings("u", "p", "h", 1521, "db", "token", "https://taxweb", 10, 8000, isolated_database / "arquivos")

    def sender(payload, settings_value):
        del payload, settings_value
        return {"http_status": 200, "duracao_ms": 42, "body": {"calcSituacao": "OK"}}

    record = send_and_record({"emitente": {"uf": "MG"}, "itensDocFiscal": [{"prodItem": {"xProd": "Farelo"}}]}, "manual", settings_value=settings, sender=sender)
    assert record["classificacao"] == "sucesso"
    assert record["http_status"] == 200
    payload_file = settings.arquivos_dir / record["payload_arquivo"]
    response_file = settings.arquivos_dir / record["response_arquivo"]
    assert payload_file.exists() and response_file.exists()
    assert json.loads(response_file.read_text(encoding="utf-8"))["calcSituacao"] == "OK"
    with db.get_connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM testes").fetchone()[0] == 1
