"""Configuração da aplicação e carregamento seguro do ambiente."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

LOGGER = logging.getLogger(__name__)
ROOT_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    """Configuração tipada da aplicação."""

    oracle_user: str | None
    oracle_password: str | None
    oracle_host: str | None
    oracle_port: int | None
    oracle_dbname: str | None
    taxreform_token: str | None
    taxweb_base_url: str
    max_notas: int
    porta: int
    arquivos_dir: Path
    taxreform_client_id: str | None = None
    taxreform_client_secret: str | None = None
    taxweb_token_url: str | None = None
    proxy_mode: str = "auto"
    proxy_url: str | None = None
    proxy_user: str | None = None
    proxy_pass: str | None = None
    no_proxy: str = "localhost,127.0.0.1"
    proxy_ca_bundle: str | None = None
    tls_verify: bool = True

    @property
    def oracle_configured(self) -> bool:
        """Indica se todos os dados necessários à conexão Oracle existem."""
        return all((self.oracle_user, self.oracle_password, self.oracle_host, self.oracle_port, self.oracle_dbname))

    @property
    def taxweb_auth_configured(self) -> bool:
        """Indica se há token manual ou credenciais OAuth2 para envio."""
        return bool(self.taxreform_token or (self.taxreform_client_id and self.taxreform_client_secret))

    @property
    def resolved_taxweb_token_url(self) -> str:
        """Retorna a URL OAuth configurada ou a URL padrão da TaxWeb."""
        return self.taxweb_token_url or f"{self.taxweb_base_url.rstrip('/')}/oauth2/token"

    @property
    def configured(self) -> dict[str, bool]:
        """Informa quais variáveis possuem valor, sem expor segredos."""
        return {
            "ORACLE_USER": bool(self.oracle_user),
            "ORACLE_PASSWORD": bool(self.oracle_password),
            "ORACLE_HOST": bool(self.oracle_host),
            "ORACLE_PORT": self.oracle_port is not None,
            "ORACLE_DBNAME": bool(self.oracle_dbname),
            "TAXREFORM_TOKEN": bool(self.taxreform_token),
            "TAXREFORM_CLIENT_ID": bool(self.taxreform_client_id),
            "TAXREFORM_CLIENT_SECRET": bool(self.taxreform_client_secret),
            "TAXWEB_TOKEN_URL": bool(self.resolved_taxweb_token_url and self.taxweb_base_url),
            "TAXWEB_BASE_URL": bool(self.taxweb_base_url),
            "MAX_NOTAS": self.max_notas > 0,
            "PORTA": self.porta > 0,
            "ARQUIVOS_DIR": bool(self.arquivos_dir),
            "PROXY_URL": bool(self.proxy_url),
            "PROXY_USER": bool(self.proxy_user),
            "PROXY_PASS": bool(self.proxy_pass),
            "PROXY_CA_BUNDLE": bool(self.proxy_ca_bundle),
        }


def _positive_int(name: str, default: int) -> int:
    value = os.getenv(name, str(default)).strip()
    try:
        parsed = int(value)
    except ValueError:
        LOGGER.warning("%s inválida; usando o padrão %s.", name, default)
        return default
    if parsed <= 0:
        LOGGER.warning("%s deve ser positiva; usando o padrão %s.", name, default)
        return default
    return parsed


def _optional_positive_int(name: str) -> int | None:
    """Lê um inteiro obrigatório apenas quando a variável foi informada."""
    value = os.getenv(name, "").strip()
    if not value:
        return None
    try:
        parsed = int(value)
    except ValueError:
        LOGGER.warning("%s inválida.", name)
        return None
    if parsed <= 0:
        LOGGER.warning("%s deve ser positiva.", name)
        return None
    return parsed


def _bool_env(name: str, default: bool) -> bool:
    """Lê booleano de ambiente sem interromper a inicialização."""
    value = os.getenv(name, str(default)).strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    LOGGER.warning("%s inválida; usando o padrão %s.", name, default)
    return default


def load_settings() -> Settings:
    """Carrega `.env`, aplica padrões e registra variáveis ausentes."""
    load_dotenv(ROOT_DIR / ".env")
    oracle_user = os.getenv("ORACLE_USER") or None
    oracle_password = os.getenv("ORACLE_PASSWORD") or None
    oracle_host = os.getenv("ORACLE_HOST") or None
    oracle_port = _optional_positive_int("ORACLE_PORT")
    oracle_dbname = os.getenv("ORACLE_DBNAME") or None
    token = os.getenv("TAXREFORM_TOKEN") or None
    client_id = os.getenv("TAXREFORM_CLIENT_ID") or None
    client_secret = os.getenv("TAXREFORM_CLIENT_SECRET") or None
    base_url = os.getenv("TAXWEB_BASE_URL", "").strip()
    token_url = os.getenv("TAXWEB_TOKEN_URL") or None
    proxy_mode = os.getenv("PROXY_MODE", "auto").strip().lower()
    if proxy_mode not in {"auto", "env", "off"}:
        LOGGER.warning("PROXY_MODE inválido; usando auto.")
        proxy_mode = "auto"
    proxy_url = os.getenv("PROXY_URL") or os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY") or None
    arquivos_dir = Path(os.getenv("ARQUIVOS_DIR", "./arquivos"))
    if not arquivos_dir.is_absolute():
        arquivos_dir = ROOT_DIR / arquivos_dir

    settings = Settings(
        oracle_user=oracle_user,
        oracle_password=oracle_password,
        oracle_host=oracle_host,
        oracle_port=oracle_port,
        oracle_dbname=oracle_dbname,
        taxreform_token=token,
        taxweb_base_url=base_url,
        max_notas=_positive_int("MAX_NOTAS", 10),
        porta=_positive_int("PORTA", 8000),
        arquivos_dir=arquivos_dir,
        taxreform_client_id=client_id,
        taxreform_client_secret=client_secret,
        taxweb_token_url=token_url,
        proxy_mode=proxy_mode,
        proxy_url=proxy_url,
        proxy_user=os.getenv("PROXY_USER") or None,
        proxy_pass=os.getenv("PROXY_PASS") or None,
        no_proxy=os.getenv("NO_PROXY", "localhost,127.0.0.1"),
        proxy_ca_bundle=os.getenv("PROXY_CA_BUNDLE") or None,
        tls_verify=_bool_env("TLS_VERIFY", True),
    )
    for name, configured in settings.configured.items():
        if not configured and name not in {"ORACLE_USER", "ORACLE_PASSWORD", "ORACLE_HOST", "ORACLE_PORT", "ORACLE_DBNAME", "TAXREFORM_TOKEN", "TAXREFORM_CLIENT_ID", "TAXREFORM_CLIENT_SECRET", "TAXWEB_TOKEN_URL"}:
            LOGGER.warning("Variável de configuração ausente ou inválida: %s", name)
    missing_oracle = [name for name in ("ORACLE_USER", "ORACLE_PASSWORD", "ORACLE_HOST", "ORACLE_PORT", "ORACLE_DBNAME") if not settings.configured[name]]
    if missing_oracle:
        LOGGER.warning("Configuração Oracle incompleta (%s): execução Oracle desabilitada.", ", ".join(missing_oracle))
    if not settings.taxweb_auth_configured:
        LOGGER.warning("TaxWeb sem autenticação: configure OAuth2 ou TAXREFORM_TOKEN para override manual.")
    return settings


settings = load_settings()
