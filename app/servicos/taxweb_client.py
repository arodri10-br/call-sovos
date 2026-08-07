"""Cliente HTTP da TaxWeb, sem expor token ao navegador."""

from __future__ import annotations

from time import perf_counter
from typing import Any

import httpx

from app.config import Settings, settings

TIMEOUT_SECONDS = 60


def send_payload(payload: dict[str, Any], settings_value: Settings = settings) -> dict[str, Any]:
    """Envia um payload ao calctaxes e converte falhas de rede em resposta local."""
    if not settings_value.taxreform_token or not settings_value.taxweb_base_url:
        return {"http_status": None, "duracao_ms": 0, "body": {"erro_local": "Token ou URL base TaxWeb não configurados."}}
    url = f"{settings_value.taxweb_base_url.rstrip('/')}/calctaxes"
    started = perf_counter()
    try:
        with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
            response = client.post(url, json=payload, headers={"Authorization": f"Bearer {settings_value.taxreform_token}", "Accept": "application/json", "Content-Type": "application/json"})
        duration = round((perf_counter() - started) * 1000)
        try:
            body: Any = response.json()
        except ValueError:
            body = response.text
        return {"http_status": response.status_code, "duracao_ms": duration, "body": body}
    except httpx.HTTPError as error:
        duration = round((perf_counter() - started) * 1000)
        return {"http_status": None, "duracao_ms": duration, "body": {"erro_local": str(error)}}
