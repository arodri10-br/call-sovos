"""Resolução segura de proxy corporativo para as chamadas TaxWeb."""

from __future__ import annotations

import logging
import re
import socket
import time
from typing import Any, Callable
from urllib.parse import quote, urlsplit, urlunsplit
from urllib.request import getproxies

import httpx

from app.config import Settings, settings

LOGGER = logging.getLogger(__name__)


def _no_proxy_hosts(value: str) -> set[str]:
    """Normaliza as exceções de proxy e sempre preserva o servidor local."""
    return {item.strip().lower().lstrip(".") for item in f"{value},localhost,127.0.0.1".split(",") if item.strip()}


def _bypasses_proxy(url: str, no_proxy: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == item or host.endswith(f".{item}") for item in _no_proxy_hosts(no_proxy))


def _with_credentials(proxy_url: str, proxy_user: str | None, proxy_pass: str | None) -> str:
    """Inclui Basic auth na URL sem deixar credenciais disponíveis para logs."""
    if not proxy_user or "@" in urlsplit(proxy_url).netloc:
        return proxy_url
    parsed = urlsplit(proxy_url)
    password = quote(proxy_pass or "", safe="")
    username = quote(proxy_user, safe="")
    return urlunsplit((parsed.scheme, f"{username}:{password}@{parsed.netloc}", parsed.path, parsed.query, parsed.fragment))


def _normalize_proxy_url(value: str) -> str | None:
    """Normaliza formatos do Windows para a URL HTTP aceita pelo httpx."""
    proxy_url = value.strip()
    reversed_url = re.fullmatch(r"(?P<host>[^/:]+)://(?P<port>\d+)", proxy_url)
    if reversed_url:
        proxy_url = f"http://{reversed_url.group('host')}:{reversed_url.group('port')}"
    elif "://" not in proxy_url:
        proxy_url = f"http://{proxy_url}"
    parsed = urlsplit(proxy_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        LOGGER.warning("URL de proxy inválida; conexão direta será usada.")
        return None
    try:
        port = parsed.port
    except ValueError:
        LOGGER.warning("Porta de proxy inválida; conexão direta será usada.")
        return None
    netloc = parsed.hostname + (f":{port}" if port else "")
    return urlunsplit((parsed.scheme, netloc, "", "", ""))


def mask_proxy(proxy_url: str | None) -> str | None:
    """Mascara senha de proxy para UI e logs."""
    if not proxy_url:
        return None
    parsed = urlsplit(proxy_url)
    if parsed.username is None:
        return proxy_url
    username = quote(parsed.username, safe="")
    host = parsed.hostname or ""
    port = f":{parsed.port}" if parsed.port else ""
    return urlunsplit((parsed.scheme, f"{username}:***@{host}{port}", parsed.path, parsed.query, parsed.fragment))


def _pac_proxy(url_destino: str, pac_url: str) -> str | None:
    """Resolve uma URL PAC, deixando falhas isoladas da aplicação."""
    from pypac import get_pac  # Import tardio para não tornar o startup frágil.
    from pypac.resolver import ProxyResolver

    pac = get_pac(url=pac_url)
    if not pac:
        return None
    resolved = ProxyResolver(pac).get_proxy_for_requests(url_destino)
    return resolved.get("https") or resolved.get("http")


def _pac_url() -> str | None:
    """Obtém AutoConfigURL do registro Windows quando disponível."""
    try:
        from pypac.os_settings import autoconfig_url_from_registry

        return autoconfig_url_from_registry()
    except Exception as error:  # pragma: no cover - depende do sistema operacional
        LOGGER.debug("PAC do Windows indisponível: %s", error)
        return None


def resolver_proxy(
    url_destino: str,
    settings_value: Settings = settings,
    proxies_getter: Callable[[], dict[str, str]] = getproxies,
    pac_url_getter: Callable[[], str | None] = _pac_url,
    pac_resolver: Callable[[str, str], str | None] = _pac_proxy,
) -> dict[str, str] | None:
    """Resolve a configuração pronta para ``httpx.Client(proxy=...)``."""
    if settings_value.proxy_mode == "off" or _bypasses_proxy(url_destino, settings_value.no_proxy):
        return None

    proxy_url = settings_value.proxy_url
    mechanism = "env" if proxy_url else None
    if not proxy_url and settings_value.proxy_mode == "auto":
        detected = proxies_getter()
        proxy_url = detected.get("https") or detected.get("http")
        mechanism = "windows" if proxy_url else None
        if not proxy_url:
            pac_url = pac_url_getter()
            if pac_url:
                try:
                    proxy_url = pac_resolver(url_destino, pac_url)
                    mechanism = "pac" if proxy_url else None
                except Exception as error:  # pragma: no cover - biblioteca/arquivo externo
                    LOGGER.warning("Não foi possível resolver PAC corporativo; seguindo sem proxy: %s", error)
    if not proxy_url:
        return None
    proxy_url = _normalize_proxy_url(proxy_url)
    if not proxy_url:
        return None
    proxy_url = _with_credentials(proxy_url, settings_value.proxy_user, settings_value.proxy_pass)
    LOGGER.info("Proxy TaxWeb resolvido por %s: %s", mechanism, mask_proxy(proxy_url))
    return {"proxy": proxy_url, "mecanismo": mechanism or "desconhecido"}


def client_options(url_destino: str, settings_value: Settings = settings) -> dict[str, Any]:
    """Monta opções seguras do cliente HTTP para uma URL externa."""
    options: dict[str, Any] = {"trust_env": False}
    proxy = resolver_proxy(url_destino, settings_value)
    if proxy:
        options["proxy"] = proxy["proxy"]
    if settings_value.proxy_ca_bundle:
        options["verify"] = settings_value.proxy_ca_bundle
    else:
        options["verify"] = settings_value.tls_verify
    if not settings_value.tls_verify:
        LOGGER.warning("TLS_VERIFY=false: a verificação TLS está desabilitada somente para diagnóstico.")
    return options


def diagnostico(settings_value: Settings = settings) -> dict[str, object]:
    """Expõe diagnóstico seguro sem vazar senha ou credenciais."""
    url = settings_value.taxweb_base_url or "https://localhost"
    resolved = resolver_proxy(url, settings_value)
    return {
        "modo": settings_value.proxy_mode,
        "mecanismo": "direto" if not resolved else resolved["mecanismo"],
        "proxy_efetivo": mask_proxy(resolved["proxy"]) if resolved else None,
        "pac": bool(_pac_url()) if settings_value.proxy_mode == "auto" and not settings_value.proxy_url else False,
        "ca_bundle": bool(settings_value.proxy_ca_bundle),
        "tls_verify": settings_value.tls_verify,
        "no_proxy": sorted(_no_proxy_hosts(settings_value.no_proxy)),
    }


def mensagem_407() -> str:
    """Mensagem segura e acionável para autenticação de proxy corporativo."""
    return "O proxy corporativo exigiu autenticação (HTTP 407). Configure PROXY_USER/PROXY_PASS se aceitar Basic ou use o px local em PROXY_URL=http://127.0.0.1:3128 para SSO Windows."


def testar_conectividade(settings_value: Settings = settings, client_factory: Callable[..., httpx.Client] = httpx.Client) -> dict[str, object]:
    """Testa DNS e GET leve na TaxWeb, retornando diagnóstico seguro."""
    url = f"{settings_value.taxweb_base_url.rstrip('/')}/version" if settings_value.taxweb_base_url else ""
    if not url:
        return {"ok": False, "erro": "configuracao", "detalhe": "Configure TAXWEB_BASE_URL para testar conectividade."}
    host = urlsplit(url).hostname or ""
    started = time.perf_counter()
    try:
        socket.gethostbyname(host)
        with client_factory(timeout=15, **client_options(url, settings_value)) as client:
            response = client.get(url, headers={"Accept": "application/json"})
        detail = mensagem_407() if response.status_code == 407 else f"HTTP {response.status_code}"
        return {"ok": response.status_code < 400, "dns_ok": True, "http_status": response.status_code, "duracao_ms": round((time.perf_counter() - started) * 1000), "proxy": diagnostico(settings_value)["proxy_efetivo"], "detalhe": detail}
    except (httpx.HTTPError, OSError) as error:
        return {"ok": False, "dns_ok": False, "http_status": None, "duracao_ms": round((time.perf_counter() - started) * 1000), "proxy": diagnostico(settings_value)["proxy_efetivo"], "detalhe": str(error)}
