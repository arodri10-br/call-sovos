"""Testes opcionais da conexão real com Oracle."""

from __future__ import annotations

import os

import pytest

from app.servicos.oracle_client import ping


@pytest.mark.integracao
@pytest.mark.skipif(os.getenv("RUN_INTEGRATION") != "1", reason="Defina RUN_INTEGRATION=1 para testar Oracle real.")
def test_ping_oracle_real() -> None:
    """Confirma a conectividade real apenas quando solicitado explicitamente."""
    assert ping()["conectado"] is True
