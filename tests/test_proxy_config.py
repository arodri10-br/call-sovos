"""Testes da resolução segura de proxy corporativo."""

from __future__ import annotations

import logging
from pathlib import Path

from app.config import Settings
from app.servicos.proxy_config import client_options, diagnostico, resolver_proxy


def proxy_settings(**changes: object) -> Settings:
    """Cria configuração isolada para cenários de proxy."""
    values: dict[str, object] = {
        "oracle_user": None,
        "oracle_password": None,
        "oracle_host": None,
        "oracle_port": None,
        "oracle_dbname": None,
        "taxreform_token": None,
        "taxweb_base_url": "https://taxweb.empresa.test",
        "max_notas": 10,
        "porta": 8000,
        "arquivos_dir": Path("arquivos"),
        "proxy_mode": "auto",
        "no_proxy": "localhost,127.0.0.1",
    }
    values.update(changes)
    return Settings(**values)


def test_proxy_explicito_tem_precedencia_e_mascara_credenciais(caplog) -> None:
    config = proxy_settings(proxy_url="http://proxy.env:8080", proxy_user="andre", proxy_pass="segredo")
    with caplog.at_level(logging.INFO):
        proxy = resolver_proxy("https://taxweb.empresa.test/version", config, proxies_getter=lambda: {"https": "http://proxy.windows:8080"})
    assert proxy and proxy["proxy"] == "http://andre:segredo@proxy.env:8080"
    assert proxy["mecanismo"] == "env"
    assert "segredo" not in caplog.text
    info = diagnostico(config)
    assert info["proxy_efetivo"] == "http://andre:***@proxy.env:8080"


def test_auto_usa_proxy_do_windows_e_pac_falho_nao_interrompe() -> None:
    config = proxy_settings()
    detected = resolver_proxy("https://taxweb.empresa.test", config, proxies_getter=lambda: {"https": "http://proxy.windows:8080"})
    assert detected and detected["mecanismo"] == "windows"
    pac = resolver_proxy("https://taxweb.empresa.test", config, proxies_getter=lambda: {}, pac_url_getter=lambda: "http://pac/script.pac", pac_resolver=lambda *_: "http://proxy.pac:8080")
    assert pac and pac["mecanismo"] == "pac"
    direct = resolver_proxy("https://taxweb.empresa.test", config, proxies_getter=lambda: {}, pac_url_getter=lambda: "http://pac/script.pac", pac_resolver=lambda *_: (_ for _ in ()).throw(RuntimeError("PAC indisponível")))
    assert direct is None


def test_mode_off_e_no_proxy_ignoram_proxy() -> None:
    off = proxy_settings(proxy_mode="off", proxy_url="http://proxy:8080")
    assert resolver_proxy("https://taxweb.empresa.test", off) is None
    config = proxy_settings(proxy_url="http://proxy:8080")
    assert resolver_proxy("http://localhost:8000", config) is None
    assert resolver_proxy("http://127.0.0.1:8000", config) is None


def test_normaliza_formato_host_esquema_porta_do_proxy_corporativo() -> None:
    config = proxy_settings(proxy_url="web.prod.proxy.cargill.com://4200", proxy_user="andre", proxy_pass="segredo")
    proxy = resolver_proxy("https://taxweb.empresa.test", config)
    assert proxy and proxy["proxy"] == "http://andre:segredo@web.prod.proxy.cargill.com:4200"


def test_pac_e_tls_desativado_sao_reportados_sem_credenciais(caplog) -> None:
    config = proxy_settings(tls_verify=False, proxy_url="http://usuario:senha@proxy:8080")
    with caplog.at_level(logging.WARNING):
        options = client_options("https://taxweb.empresa.test", config)
    assert options["verify"] is False
    assert "TLS_VERIFY=false" in caplog.text
    assert "senha" not in diagnostico(config)["proxy_efetivo"]
