"""Testes do editor SQL, resolução de aliases e De/Para."""

from __future__ import annotations

import pytest

from app import db
from app.db import migrate
from app.servicos.alias_parser import parse_query
from app.servicos.depara import import_mappings, list_mappings, save_mapping
from app.servicos.dicionario import sync_dictionary
from app.servicos.openapi_parser import DEFAULT_SPEC_PATH
from app.servicos.sql_validator import validate_query


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    migrate()
    sync_dictionary(spec_path=DEFAULT_SPEC_PATH)


def test_parser_query_referencia_tem_35_aliases() -> None:
    query = DEFAULT_SPEC_PATH.parent.joinpath("consulta_vendas.sql").read_text(encoding="utf-8")
    parsed = parse_query(query)
    assert len(parsed["aliases"]) == 35
    assert {"SLBNNF", "SLBSER", "SLN001"}.issubset(parsed["chaves_nf"])
    assert parsed["aliases"][0]["linha"] > 0


def test_resolucao_exata_mapeada_e_sugestao(isolated_database) -> None:
    exact = validate_query('SELECT "docfiscal.emitente.cnpj" FROM dual')
    assert exact["contadores"] == {"ok": 1, "mapeado": 0, "desconhecido": 0}

    save_mapping("emitente.cnpj_av", "emitente.cnpj")
    mapped = validate_query('SELECT "docfiscal.emitente.cnpj_av" FROM dual')
    assert mapped["aliases"][0]["estado"] == "mapeado"

    typo = validate_query('SELECT "docfiscal.emitente.cdAtividade" FROM dual')
    assert typo["aliases"][0]["estado"] == "desconhecido"
    assert "emitente.cdAtividadeEconomica" in typo["aliases"][0]["sugestoes"]


def test_import_depara_e_idempotente(isolated_database) -> None:
    items = [{"alias_sql": "emitente.cnpj_av", "caminho_api": "emitente.cnpj", "origem": "sugerido"}]
    assert import_mappings(items) == {"criados": 1, "atualizados": 0, "total": 1}
    assert import_mappings(items) == {"criados": 0, "atualizados": 1, "total": 1}
    assert len(list_mappings()) == 1


def test_query_referencia_permanece_totalmente_verde(isolated_database) -> None:
    query = DEFAULT_SPEC_PATH.parent.joinpath("consulta_vendas.sql").read_text(encoding="utf-8")
    validation = validate_query(query)
    assert validation["contadores"] == {"ok": 35, "mapeado": 0, "desconhecido": 0}
