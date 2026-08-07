"""Autenticação OAuth2 client_credentials com cache em memória."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import httpx

from app.config import Settings, settings
from app.servicos.proxy_config import client_options, mensagem_407

LOGGER = logging.getLogger(__name__)
DEFAULT_TTL_SECONDS = 1_800
EXPIRY_MARGIN_SECONDS = 60


class TaxWebAuthError(RuntimeError):
    """Erro seguro de autenticação TaxWeb, sem expor credenciais."""


class TaxWebAuthService:
    """Obtém e renova tokens OAuth2 de forma thread-safe."""

    def __init__(self, settings_value: Settings = settings, client_factory: Callable[..., httpx.Client] = httpx.Client, clock: Callable[[], float] = time.monotonic) -> None:
        self.settings = settings_value
        self.client_factory = client_factory
        self.clock = clock
        self._lock = threading.Lock()
        self._token: str | None = None
        self._expires_at = 0.0
        self._expires_at_display: datetime | None = None

    def invalidate(self) -> None:
        """Invalida somente o token obtido via OAuth2."""
        with self._lock:
            self._token = None
            self._expires_at = 0.0
            self._expires_at_display = None

    def status(self) -> dict[str, object]:
        """Expõe estado seguro da autenticação sem retornar token."""
        if self.settings.taxreform_token:
            return {"configurado": True, "override_manual": True, "cache_valido": True, "expira_em": None}
        remaining = max(0, round(self._expires_at - self.clock()))
        return {
            "configurado": bool(self.settings.taxreform_client_id and self.settings.taxreform_client_secret),
            "override_manual": False,
            "cache_valido": bool(self._token and remaining > 0),
            "expira_em": self._expires_at_display.isoformat() if self._expires_at_display and remaining > 0 else None,
        }

    def obter_token(self, force: bool = False) -> str:
        """Retorna token manual ou OAuth2 do cache, renovando quando necessário."""
        if self.settings.taxreform_token:
            return self.settings.taxreform_token
        if not self.settings.taxreform_client_id or not self.settings.taxreform_client_secret:
            raise TaxWebAuthError("Configure TAXREFORM_CLIENT_ID e TAXREFORM_CLIENT_SECRET para autenticar na TaxWeb.")
        with self._lock:
            if not force and self._token and self._expires_at > self.clock():
                return self._token
            try:
                with self.client_factory(timeout=60, **client_options(self.settings.resolved_taxweb_token_url, self.settings)) as client:
                    response = client.post(
                        self.settings.resolved_taxweb_token_url,
                        data={"grant_type": "client_credentials", "client_id": self.settings.taxreform_client_id, "client_secret": self.settings.taxreform_client_secret},
                        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
                    )
                if response.status_code == 407:
                    raise TaxWebAuthError(mensagem_407())
                response.raise_for_status()
                body: dict[str, Any] = response.json()
            except (httpx.HTTPError, ValueError) as error:
                raise TaxWebAuthError(f"Falha ao obter token OAuth2: {error}") from error
            token = body.get("access_token")
            if not isinstance(token, str) or not token:
                raise TaxWebAuthError("Resposta OAuth2 sem access_token.")
            try:
                ttl = int(body.get("expires_in", DEFAULT_TTL_SECONDS))
            except (TypeError, ValueError):
                ttl = DEFAULT_TTL_SECONDS
            cache_ttl = max(0, ttl - EXPIRY_MARGIN_SECONDS)
            self._token = token
            self._expires_at = self.clock() + cache_ttl
            self._expires_at_display = datetime.now(timezone.utc) + timedelta(seconds=cache_ttl)
            LOGGER.info("Token OAuth2 obtido; cache válido por %ss.", cache_ttl)
            return token


auth_service = TaxWebAuthService()


def obter_token(force: bool = False) -> str:
    """Atalho para o serviço compartilhado de autenticação."""
    return auth_service.obter_token(force)
