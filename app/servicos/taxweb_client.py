"""Cliente HTTP da TaxWeb autenticado por OAuth2 ou override manual."""

from __future__ import annotations

from time import perf_counter
from typing import Any, Callable

import httpx

from app.config import Settings, settings
from app.servicos.taxweb_auth import TaxWebAuthError, TaxWebAuthService, auth_service
from app.servicos.proxy_config import client_options, mensagem_407

TIMEOUT_SECONDS = 60


def _body(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return response.text


def send_payload(
    payload: dict[str, Any],
    settings_value: Settings = settings,
    auth: TaxWebAuthService | None = None,
    client_factory: Callable[..., httpx.Client] | None = None,
) -> dict[str, Any]:
    """Envia ao calctaxes e renova token uma vez quando receber HTTP 401."""
    if not settings_value.taxweb_base_url or not settings_value.taxweb_auth_configured:
        return {"http_status": None, "duracao_ms": 0, "body": {"erro": "autenticacao", "detalhe": "TaxWeb sem URL ou autenticação configurada."}}
    factory = client_factory or httpx.Client
    token_service = auth or (auth_service if settings_value is settings else TaxWebAuthService(settings_value, client_factory=factory))
    url = f"{settings_value.taxweb_base_url.rstrip('/')}/calctaxes"
    started = perf_counter()
    try:
        token = token_service.obter_token()
        with factory(timeout=TIMEOUT_SECONDS, **client_options(url, settings_value)) as client:
            response = client.post(url, json=payload, headers={"Authorization": f"Bearer {token}", "Accept": "application/json", "Content-Type": "application/json"})
            if response.status_code == 407:
                duration = round((perf_counter() - started) * 1000)
                return {"http_status": 407, "duracao_ms": duration, "body": {"erro": "proxy_autenticacao", "detalhe": mensagem_407()}}
            if response.status_code == 401:
                token_service.invalidate()
                token = token_service.obter_token(force=True)
                response = client.post(url, json=payload, headers={"Authorization": f"Bearer {token}", "Accept": "application/json", "Content-Type": "application/json"})
                if response.status_code == 401:
                    duration = round((perf_counter() - started) * 1000)
                    return {"http_status": 401, "duracao_ms": duration, "body": {"erro": "autenticacao", "detalhe": "A TaxWeb recusou o token após uma renovação."}}
        duration = round((perf_counter() - started) * 1000)
        return {"http_status": response.status_code, "duracao_ms": duration, "body": _body(response)}
    except TaxWebAuthError as error:
        duration = round((perf_counter() - started) * 1000)
        return {"http_status": None, "duracao_ms": duration, "body": {"erro": "autenticacao", "detalhe": str(error)}}
    except httpx.HTTPError as error:
        duration = round((perf_counter() - started) * 1000)
        return {"http_status": None, "duracao_ms": duration, "body": {"erro_local": str(error)}}
