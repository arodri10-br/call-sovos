"""Entry point da aplicação FastAPI."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.db import get_connection, migrate, table_counts
from app.servicos.dicionario import dictionary_meta, search_attributes, sync_dictionary

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Inicializa o banco e a pasta de artefatos."""
    settings.arquivos_dir.mkdir(parents=True, exist_ok=True)
    migrate()
    sync_dictionary()
    yield


app = FastAPI(title="callSovos", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    """Entrega a casca da aplicação."""
    del request
    with open("app/templates/index.html", encoding="utf-8") as template:
        return HTMLResponse(template.read())


@app.get("/api/status")
async def status() -> dict[str, object]:
    """Retorna o estado operacional sem revelar credenciais."""
    database_ok = True
    counts: dict[str, int] = {}
    try:
        migrate()
        counts = table_counts()
        with get_connection() as connection:
            connection.execute("SELECT 1")
    except Exception:  # pragma: no cover - caminho de falha operacional
        database_ok = False
    return {
        "versao_app": app.version,
        "variaveis_configuradas": settings.configured,
        "banco_ok": database_ok,
        "contagem_registros": counts,
        "dicionario": dictionary_meta(),
    }


@app.get("/api/dicionario")
async def dictionary(filter_text: str = Query(default="", alias="filtro", max_length=200)) -> dict[str, object]:
    """Busca caminhos ativos do dicionário DocFiscal."""
    attributes = search_attributes(filter_text)
    return {"atributos": attributes, "total": len(attributes), "filtro": filter_text}


@app.post("/api/dicionario/sync")
async def dictionary_sync() -> dict[str, object]:
    """Força a releitura e sincronização do spec OpenAPI."""
    return sync_dictionary(force=True)
