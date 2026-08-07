"""Testes das funcionalidades finais de comparação e reexecução."""

from __future__ import annotations

import asyncio
from pathlib import Path

from app.config import Settings
from main import compare_tests, rerun_test


def test_comparacao_retorna_os_dois_responses(monkeypatch) -> None:
    details = {
        1: {"id": 1, "response": {"vlICMS": 10}, "classificacao": "sucesso"},
        2: {"id": 2, "response": {"vlICMS": 11}, "classificacao": "sucesso"},
    }
    monkeypatch.setattr("main.get_test_detail", lambda test_id: details.get(test_id))
    result = asyncio.run(compare_tests(1, 2))
    assert result["esquerda"]["response"]["vlICMS"] == 10
    assert result["direita"]["response"]["vlICMS"] == 11


def test_reexecucao_mantem_rastreabilidade(monkeypatch, tmp_path) -> None:
    configured = Settings("u", "p", "h", 1521, "db", "token", "https://taxweb", 10, 8000, Path(tmp_path))
    original = {"id": 8, "payload": {"emitente": {"uf": "MG"}}, "origem": "manual", "chave_nf": "chave", "sql_versao_id": None, "dados_brutos": None}
    received = {}

    def fake_send(payload, origin, nf_key, sql_version_id, raw_data, observation):
        received.update({"payload": payload, "origin": origin, "nf_key": nf_key, "observation": observation})
        return {"id": 9, "classificacao": "sucesso"}

    monkeypatch.setattr("main.settings", configured)
    monkeypatch.setattr("main.get_test_detail", lambda test_id: original if test_id == 8 else None)
    monkeypatch.setattr("main.send_and_record", fake_send)
    result = asyncio.run(rerun_test(8))
    assert result["teste"]["id"] == 9
    assert received["payload"] == original["payload"]
    assert received["observation"] == "Reexecução do teste #8."
