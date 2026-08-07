"""Testes do histórico, detalhe, atualização manual e ZIP."""

from __future__ import annotations

from io import BytesIO
from zipfile import ZipFile

import pytest

from app import db
from app.config import Settings
from app.db import migrate
from app.servicos.testes import build_zip, get_test_detail, list_tests, send_and_record, update_test


@pytest.fixture
def history_data(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    migrate()
    settings = Settings("u", "p", "h", 1521, "db", "token", "https://taxweb", 10, 8000, tmp_path / "arquivos")

    def sender(payload, settings_value):
        del payload, settings_value
        return {"http_status": 200, "duracao_ms": 12, "body": {"calcSituacao": "OK", "vlICMS": 10}}

    first = send_and_record({"emitente": {"uf": "MG"}, "itensDocFiscal": []}, "manual", settings_value=settings, sender=sender)
    second = send_and_record({"emitente": {"uf": "SP"}, "itensDocFiscal": []}, "oracle", "1/55/NS/2", settings_value=settings, sender=sender, raw_data=[{"DEBUG": "linha"}])
    return settings, first, second


def test_listagem_e_detalhe_com_dados_brutos(history_data) -> None:
    settings, first, second = history_data
    rows = list_tests()
    assert [row["id"] for row in rows] == [second["id"], first["id"]]
    detail = get_test_detail(second["id"], settings.arquivos_dir)
    assert detail["payload"]["emitente"]["uf"] == "SP"
    assert detail["response"]["vlICMS"] == 10
    assert detail["dados_brutos"] == [{"DEBUG": "linha"}]


def test_classificacao_manual_tem_prioridade(history_data) -> None:
    settings, first, _ = history_data
    detail = update_test(first["id"], classification="erro", observation="Revisado manualmente")
    assert detail["classificacao"] == "erro"
    assert detail["classificacao_origem"] == "manual"
    assert detail["observacao"] == "Revisado manualmente"
    assert get_test_detail(first["id"], settings.arquivos_dir)["classificacao"] == "erro"


def test_zip_contem_artefatos_de_multiplos_testes(history_data) -> None:
    settings, first, second = history_data
    filename, content = build_zip([first["id"], second["id"]], settings.arquivos_dir)
    assert filename.startswith("callSovos_testes_") and filename.endswith(".zip")
    with ZipFile(BytesIO(content)) as archive:
        names = archive.namelist()
    assert f"teste_{first['id']}/payload_{first['id']}.json" in names
    assert f"teste_{second['id']}/response_{second['id']}.json" in names
    assert f"teste_{second['id']}/raw_{second['id']}.json" in names
