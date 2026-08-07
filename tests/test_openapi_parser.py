"""Testes do parser e da sincronização do dicionário."""

from __future__ import annotations

import json

import pytest

from app import db
from app.db import migrate
from app.servicos.dicionario import sync_dictionary
from app.servicos.openapi_parser import DEFAULT_SPEC_PATH, parse_openapi


def test_parser_real_tem_ordem_contagem_e_caminhos_conhecidos() -> None:
    attributes = parse_openapi()
    paths = [attribute.caminho for attribute in attributes]
    assert 970 <= len(attributes) <= 1180
    assert paths == sorted(paths)
    assert not any(path.startswith("NFe.") for path in paths)
    assert "tratamentoEspecial" not in paths
    assert "allNaturezaOperacao" not in paths
    assert next(item for item in attributes if item.caminho == "emitente.cnpj").tipo == "string"
    item_ncm = next(item for item in attributes if item.caminho == "itensDocFiscal.prodItem.NCM")
    assert item_ncm.em_array == 1
    assert next(item for item in attributes if item.caminho == "itensDocFiscal.vlUnitario").tipo == "number"


def test_parser_protege_ciclo(tmp_path) -> None:
    spec_path = tmp_path / "ciclo.json"
    spec_path.write_text(
        json.dumps(
            {
                "components": {
                    "schemas": {
                        "DocFiscal": {"type": "object", "properties": {"nome": {"type": "string"}, "filho": {"$ref": "#/components/schemas/Filho"}}},
                        "Filho": {"type": "object", "properties": {"valor": {"type": "number"}, "pai": {"$ref": "#/components/schemas/DocFiscal"}}},
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    attributes = parse_openapi(spec_path)
    assert {attribute.caminho for attribute in attributes} == {"filho.valor", "nome"}


def test_parser_ignora_propriedade_write_only(tmp_path) -> None:
    spec_path = tmp_path / "write-only.json"
    spec_path.write_text(
        json.dumps({"components": {"schemas": {"DocFiscal": {"type": "object", "properties": {"enviavel": {"type": "string"}, "interno": {"type": "string", "writeOnly": True}}}}}}),
        encoding="utf-8",
    )
    assert [attribute.caminho for attribute in parse_openapi(spec_path)] == ["enviavel"]


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    migrate()


def test_sync_idempotente(isolated_database) -> None:
    first = sync_dictionary(spec_path=DEFAULT_SPEC_PATH)
    second = sync_dictionary(spec_path=DEFAULT_SPEC_PATH)
    assert first["sincronizado"] is True
    assert second["sincronizado"] is False
    with db.get_connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM api_atributos WHERE ativo = 1").fetchone()[0] == first["total_atributos"]
        assert connection.execute("SELECT COUNT(*) FROM api_spec_meta").fetchone()[0] == 1


def test_sync_inativa_atributos_excluidos_sem_deletar(isolated_database) -> None:
    with db.get_connection() as connection:
        connection.execute("INSERT INTO api_atributos(caminho, tipo, ativo) VALUES ('NFe.infNFe.cUF', 'string', 1)")
        connection.commit()
    sync_dictionary(force=True, spec_path=DEFAULT_SPEC_PATH)
    with db.get_connection() as connection:
        row = connection.execute("SELECT ativo FROM api_atributos WHERE caminho = 'NFe.infNFe.cUF'").fetchone()
    assert row["ativo"] == 0
