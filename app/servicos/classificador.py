"""Classificação isolada das respostas recebidas da TaxWeb."""

from __future__ import annotations

from typing import Any


def classify_response(http_status: int | None, body: Any) -> str:
    """Classifica a resposta usando as regras baseline da TaxWeb.

    Regras: status fora de 2xx, corpo vazio/não JSON, ``calcSituacao`` com
    ERRO/FALHA/EXCEPTION/INVALID ou mensagens contendo ERRO/EXCEPTION são
    erros. Respostas 2xx restantes são sucesso. As regras devem ser
    recalibradas com exemplos reais sanitizados de sucesso e erro funcional.
    """
    if http_status is None or not 200 <= http_status < 300:
        return "erro"
    if not isinstance(body, dict) or not body:
        return "erro"
    situation = str(body.get("calcSituacao", "")).upper()
    if any(term in situation for term in ("ERRO", "FALHA", "EXCEPTION", "INVALID")):
        return "erro"
    messages = body.get("mensagens", [])
    if isinstance(messages, list):
        for message in messages:
            text = message if isinstance(message, str) else " ".join(str(value) for value in message.values()) if isinstance(message, dict) else str(message)
            if "ERRO" in text.upper() or "EXCEPTION" in text.upper():
                return "erro"
    return "sucesso"
