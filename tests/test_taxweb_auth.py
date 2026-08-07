"""Testes do OAuth2 client_credentials da TaxWeb."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import sleep

from app.config import Settings
from app.servicos.taxweb_auth import TaxWebAuthService
from app.servicos.taxweb_client import send_payload


class FakeResponse:
    def __init__(self, status_code: int = 200, body: dict | None = None) -> None:
        self.status_code = status_code
        self._body = body or {}
        self.text = "texto"

    def json(self) -> dict:
        return self._body

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeClient:
    def __init__(self, calls: list, responses: list[FakeResponse], delay: float = 0) -> None:
        self.calls, self.responses, self.delay = calls, responses, delay

    def __enter__(self):
        return self

    def __exit__(self, *args) -> bool:
        return False

    def post(self, url: str, **kwargs):
        self.calls.append((url, kwargs))
        if self.delay:
            sleep(self.delay)
        return self.responses.pop(0)


def oauth_settings() -> Settings:
    return Settings("u", "p", "h", 1521, "db", None, "https://taxweb", 10, 8000, Path("arquivos"), "client", "secret")


def test_cache_e_form_urlencoded() -> None:
    calls, responses = [], [FakeResponse(body={"access_token": "abc", "expires_in": 120})]
    service = TaxWebAuthService(oauth_settings(), client_factory=lambda **kwargs: FakeClient(calls, responses))
    assert service.obter_token() == "abc"
    assert service.obter_token() == "abc"
    assert len(calls) == 1
    assert calls[0][1]["data"] == {"grant_type": "client_credentials", "client_id": "client", "client_secret": "secret"}
    assert calls[0][1]["headers"]["Content-Type"] == "application/x-www-form-urlencoded"


def test_expiracao_antecipa_60_segundos() -> None:
    now = [0.0]
    calls, responses = [], [FakeResponse(body={"access_token": "primeiro", "expires_in": 120}), FakeResponse(body={"access_token": "segundo", "expires_in": 120})]
    service = TaxWebAuthService(oauth_settings(), client_factory=lambda **kwargs: FakeClient(calls, responses), clock=lambda: now[0])
    assert service.obter_token() == "primeiro"
    now[0] = 61
    assert service.obter_token() == "segundo"
    assert len(calls) == 2


def test_override_manual_nao_chama_oauth() -> None:
    settings = Settings("u", "p", "h", 1521, "db", "manual", "https://taxweb", 10, 8000, Path("arquivos"), "client", "secret")
    service = TaxWebAuthService(settings, client_factory=lambda **kwargs: (_ for _ in ()).throw(AssertionError("não deveria chamar OAuth")))
    assert service.obter_token() == "manual"
    assert service.status()["override_manual"] is True


def test_retry_unico_em_401() -> None:
    calls = []
    responses = [FakeResponse(body={"access_token": "um", "expires_in": 300}), FakeResponse(status_code=401), FakeResponse(body={"access_token": "dois", "expires_in": 300}), FakeResponse(status_code=200, body={"calcSituacao": "OK"})]

    def factory(**kwargs):
        del kwargs
        return FakeClient(calls, responses)

    auth = TaxWebAuthService(oauth_settings(), client_factory=factory)
    result = send_payload({"emitente": {}}, oauth_settings(), auth=auth, client_factory=factory)
    assert result["http_status"] == 200
    assert len(calls) == 4
    assert calls[1][1]["headers"]["Authorization"] == "Bearer um"
    assert calls[3][1]["headers"]["Authorization"] == "Bearer dois"


def test_concorrencia_faz_um_unico_post_de_token() -> None:
    calls, responses = [], [FakeResponse(body={"access_token": "abc", "expires_in": 300})]
    service = TaxWebAuthService(oauth_settings(), client_factory=lambda **kwargs: FakeClient(calls, responses, delay=0.03))
    with ThreadPoolExecutor(max_workers=2) as executor:
        tokens = list(executor.map(lambda _: service.obter_token(), range(2)))
    assert tokens == ["abc", "abc"]
    assert len(calls) == 1
