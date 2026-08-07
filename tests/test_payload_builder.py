"""Testes da montagem de payloads a partir de linhas Oracle simuladas."""

from __future__ import annotations

from app.servicos.oracle_client import UnsafeQueryError, validate_read_only_query
from app.servicos.payload_builder import build_payloads


ATTRIBUTES = {
    "emitente.cnpj": {"tipo": "string", "em_array": False},
    "emitente.uf": {"tipo": "string", "em_array": False},
    "itensDocFiscal.prodItem.NCM": {"tipo": "string", "em_array": True},
    "itensDocFiscal.vlUnitario": {"tipo": "number", "em_array": True},
}
COLUMNS = [
    "SLBNNF",
    "SLBSER",
    "SLDCT",
    "SLN001",
    "docfiscal.emitente.cnpj",
    "docfiscal.emitente.uf",
    "docfiscal.itensDocFiscal.prodItem.NCM",
    "docfiscal.itensDocFiscal.vlUnitario",
    "DEBUG",
]


def test_uma_nota_com_dois_itens_e_dados_brutos() -> None:
    rows = [
        (561366, "55", "NS", 55752414, 123, "MG", "23040090", "12.50", "linha 1"),
        (561366, "55", "NS", 55752414, 123, "MG", "12010010", "15.25", "linha 2"),
    ]
    result = build_payloads(COLUMNS, rows, ATTRIBUTES)
    payload = result["payloads"][0]["payload"]
    assert result["total_notas"] == 1
    assert payload["emitente"] == {"cnpj": "123", "uf": "MG"}
    assert len(payload["itensDocFiscal"]) == 2
    assert payload["itensDocFiscal"][0]["cdItemDocFiscal"] == 1
    assert payload["itensDocFiscal"][1]["prodItem"]["NCM"] == "12010010"
    assert payload["itensDocFiscal"][0]["vlUnitario"] == 12.5
    assert result["dados_brutos"][0]["linhas"][0]["DEBUG"] == "linha 1"
    assert "docfiscal.emitente.cnpj" not in result["dados_brutos"][0]["linhas"][0]


def test_multiplas_notas_nulos_e_truncamento() -> None:
    rows = [
        (1, "1", "NS", 1, None, "MG", "1", 1, "a"),
        (2, "1", "NS", 2, 456, "SP", "2", 2, "b"),
    ]
    result = build_payloads(COLUMNS, rows, ATTRIBUTES, max_notas=1)
    payload = result["payloads"][0]["payload"]
    assert result["total_notas"] == 2
    assert result["truncadas"] == 1
    assert result["avisos"]
    assert "cnpj" not in payload["emitente"]


def test_sem_chaves_trata_resultado_como_nota_unica() -> None:
    columns = ["docfiscal.emitente.uf", "docfiscal.itensDocFiscal.prodItem.NCM"]
    result = build_payloads(columns, [("MG", "1"), ("MG", "2")], ATTRIBUTES)
    assert result["total_notas"] == 1
    assert result["payloads"][0]["chave_nf"] is None
    assert len(result["payloads"][0]["payload"]["itensDocFiscal"]) == 2
    assert result["avisos"]


def test_guard_rails_da_query() -> None:
    assert validate_read_only_query("SELECT 1 FROM dual;") == "SELECT 1 FROM dual"
    assert validate_read_only_query("WITH dados AS (SELECT 1 AS id FROM dual) SELECT * FROM dados")
    for query in ("DELETE FROM tabela", "SELECT 1; DELETE FROM tabela"):
        try:
            validate_read_only_query(query)
        except UnsafeQueryError:
            continue
        raise AssertionError("Query insegura aceita")
