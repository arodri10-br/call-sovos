"""Entry point da aplicação FastAPI."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.db import get_connection, migrate, table_counts
from app.servicos.dicionario import dictionary_meta, search_attributes, sync_dictionary
from app.servicos.depara import delete_mapping, import_mappings, list_mappings, save_mapping
from app.servicos.sql_validator import validate_query
from app.servicos.sql_versions import create_version, ensure_seed, get_version, list_versions
from app.servicos.oracle_client import OracleNotConfiguredError, UnsafeQueryError, execute_query, ping
from app.servicos.payload_builder import build_payloads
from app.servicos.payload_validation import validate_payload_types
from app.servicos.testes import build_zip, get_file_path, get_test_detail, list_tests, send_and_record, update_test
from app.config import ROOT_DIR
from app.servicos.taxweb_auth import TaxWebAuthError, auth_service
from app.servicos.proxy_config import diagnostico as proxy_diagnostico, testar_conectividade

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Inicializa o banco e a pasta de artefatos."""
    settings.arquivos_dir.mkdir(parents=True, exist_ok=True)
    migrate()
    sync_dictionary()
    ensure_seed()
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
        "servicos": {
            "oracle": settings.oracle_configured,
            "taxweb": bool(settings.taxweb_base_url and settings.taxweb_auth_configured),
            "autenticacao": auth_service.status(),
        },
        "rede_proxy": proxy_diagnostico(),
    }


@app.post("/api/rede/testar-conectividade")
async def network_connectivity() -> dict[str, object]:
    """Testa resolução DNS e acesso leve à TaxWeb via proxy configurado."""
    return testar_conectividade()


@app.get("/api/dicionario")
async def dictionary(filter_text: str = Query(default="", alias="filtro", max_length=200)) -> dict[str, object]:
    """Busca caminhos ativos do dicionário DocFiscal."""
    attributes = search_attributes(filter_text)
    return {"atributos": attributes, "total": len(attributes), "filtro": filter_text, "meta": dictionary_meta()}


@app.post("/api/dicionario/sync")
async def dictionary_sync() -> dict[str, object]:
    """Força a releitura e sincronização do spec OpenAPI."""
    return sync_dictionary(force=True)


class SqlVersionInput(BaseModel):
    """Dados para criação de versão SQL."""

    nome: str
    conteudo: str
    descricao: str | None = None


class QueryInput(BaseModel):
    """Texto SQL a validar."""

    conteudo: str


class DeParaInput(BaseModel):
    """Dados de um mapeamento alias → caminho."""

    alias_sql: str
    caminho_api: str
    origem: str = "manual"


class OracleExecutionInput(BaseModel):
    """Versão ou texto SQL a executar no Oracle."""

    sql_versao_id: int | None = None
    conteudo: str | None = None


class PayloadItemInput(BaseModel):
    """Payload e chave de NF opcional para envio."""

    payload: dict[str, object]
    chave_nf: str | None = None
    dados_brutos: object | None = None


class SendTestsInput(BaseModel):
    """Lote sequencial enviado à TaxWeb."""

    payloads: list[PayloadItemInput]
    origem: str
    sql_versao_id: int | None = None


class ManualPayloadInput(BaseModel):
    """Payload manual já convertido de JSON pelo front."""

    payload: dict[str, object]


class TestUpdateInput(BaseModel):
    """Alterações manuais de classificação e observação."""

    classificacao: str | None = None
    observacao: str | None = None


class ZipInput(BaseModel):
    """Lista de IDs incluídos no download compactado."""

    ids: list[int]


@app.get("/api/sql/versoes")
async def sql_versions() -> list[dict[str, object]]:
    """Lista as versões SQL salvas."""
    ensure_seed()
    return list_versions()


@app.post("/api/sql/versoes")
async def sql_version_create(payload: SqlVersionInput) -> dict[str, object]:
    """Salva uma versão nomeada do editor."""
    if not payload.nome.strip():
        raise HTTPException(status_code=400, detail={"erro": "Nome da versão é obrigatório", "detalhe": "Informe um nome para salvar o SQL."})
    if not payload.conteudo.strip():
        raise HTTPException(status_code=400, detail={"erro": "Conteúdo SQL é obrigatório", "detalhe": "Informe uma query antes de salvar."})
    return create_version(payload.nome, payload.conteudo, payload.descricao)


@app.get("/api/sql/versoes/{version_id}")
async def sql_version_get(version_id: int) -> dict[str, object]:
    """Retorna uma versão SQL completa."""
    version = get_version(version_id)
    if not version:
        raise HTTPException(status_code=404, detail={"erro": "Versão não encontrada", "detalhe": str(version_id)})
    return version


@app.get("/api/sql/versoes/{version_id}/comparar/{other_id}")
async def sql_version_compare(version_id: int, other_id: int) -> dict[str, object]:
    """Retorna os dois textos para comparação lado a lado no front."""
    left, right = get_version(version_id), get_version(other_id)
    if not left or not right:
        raise HTTPException(status_code=404, detail={"erro": "Versão não encontrada", "detalhe": "Confira os dois identificadores."})
    return {"esquerda": left, "direita": right}


@app.post("/api/sql/validar")
async def sql_validate(payload: QueryInput) -> dict[str, object]:
    """Valida aliases DocFiscal da query informada."""
    return validate_query(payload.conteudo)


@app.get("/api/depara")
async def depara_list() -> list[dict[str, object]]:
    """Lista os mapeamentos De/Para."""
    return list_mappings()


@app.post("/api/depara")
async def depara_create(payload: DeParaInput) -> dict[str, object]:
    """Cria um mapeamento De/Para."""
    try:
        return save_mapping(payload.alias_sql, payload.caminho_api, payload.origem)
    except (ValueError, LookupError) as error:
        raise HTTPException(status_code=400, detail={"erro": "Mapeamento inválido", "detalhe": str(error)}) from error


@app.patch("/api/depara/{mapping_id}")
async def depara_update(mapping_id: int, payload: DeParaInput) -> dict[str, object]:
    """Atualiza um mapeamento De/Para."""
    try:
        return save_mapping(payload.alias_sql, payload.caminho_api, payload.origem, mapping_id)
    except (ValueError, LookupError) as error:
        raise HTTPException(status_code=400, detail={"erro": "Mapeamento inválido", "detalhe": str(error)}) from error


@app.delete("/api/depara/{mapping_id}")
async def depara_delete(mapping_id: int) -> dict[str, object]:
    """Exclui um mapeamento De/Para."""
    if not delete_mapping(mapping_id):
        raise HTTPException(status_code=404, detail={"erro": "Mapeamento não encontrado", "detalhe": str(mapping_id)})
    return {"ok": True}


@app.get("/api/depara/exportar")
async def depara_export() -> list[dict[str, object]]:
    """Exporta mapeamentos em JSON."""
    return list_mappings()


@app.post("/api/depara/importar")
async def depara_import(payload: list[DeParaInput]) -> dict[str, int]:
    """Importa mapeamentos fazendo merge por alias_sql."""
    try:
        return import_mappings([item.model_dump() for item in payload])
    except (ValueError, LookupError) as error:
        raise HTTPException(status_code=400, detail={"erro": "Importação inválida", "detalhe": str(error)}) from error


@app.get("/api/oracle/ping")
async def oracle_ping() -> dict[str, object]:
    """Testa a disponibilidade da conexão Oracle."""
    try:
        return ping()
    except Exception as error:
        return JSONResponse(status_code=503, content={"erro": "Falha na conexão Oracle", "detalhe": str(error)})


def _payload_context() -> tuple[dict[str, dict[str, object]], dict[str, str]]:
    """Carrega tipos do dicionário e mapeamentos ativos para o builder."""
    with get_connection() as connection:
        attributes = {
            row["caminho"]: {"tipo": row["tipo"], "em_array": bool(row["em_array"])}
            for row in connection.execute("SELECT caminho, tipo, em_array FROM api_atributos WHERE ativo = 1")
        }
        mappings = {row["alias_sql"]: row["caminho_api"] for row in connection.execute("SELECT alias_sql, caminho_api FROM de_para WHERE ativo = 1")}
    return attributes, mappings


@app.post("/api/oracle/executar")
async def oracle_execute(payload: OracleExecutionInput) -> dict[str, object]:
    """Executa SQL validado no Oracle e retorna previews dos payloads montados."""
    query = payload.conteudo
    if payload.sql_versao_id is not None:
        version = get_version(payload.sql_versao_id)
        if not version:
            return JSONResponse(status_code=404, content={"erro": "Versão não encontrada", "detalhe": str(payload.sql_versao_id)})
        query = str(version["conteudo"])
    if not query or not query.strip():
        return JSONResponse(status_code=400, content={"erro": "SQL ausente", "detalhe": "Informe uma versão ou o texto da query."})
    validation = validate_query(query)
    if not validation["pode_executar"]:
        return JSONResponse(status_code=422, content={"erro": "Aliases desconhecidos", "detalhe": "Resolva todos os aliases antes de executar.", "validacao": validation})
    try:
        columns, rows = execute_query(query)
    except OracleNotConfiguredError as error:
        return JSONResponse(status_code=503, content={"erro": "Oracle não configurado", "detalhe": str(error)})
    except UnsafeQueryError as error:
        return JSONResponse(status_code=400, content={"erro": "SQL não permitido", "detalhe": str(error)})
    except Exception as error:
        return JSONResponse(status_code=503, content={"erro": "Falha ao executar no Oracle", "detalhe": str(error)})
    attributes, mappings = _payload_context()
    return build_payloads(columns, rows, attributes, mappings, settings.max_notas)


@app.get("/api/payload-manual/exemplo")
async def manual_payload_example() -> object:
    """Retorna o payload de fallback incluído no projeto."""
    import json

    return json.loads((ROOT_DIR / "referencia" / "payload_exemplo.json").read_text(encoding="utf-8"))


@app.post("/api/payload-manual/validar")
async def manual_payload_validate(payload: ManualPayloadInput) -> dict[str, object]:
    """Gera avisos de tipo sem bloquear o envio manual."""
    attributes, _ = _payload_context()
    return {"avisos": validate_payload_types(payload.payload, attributes)}


@app.post("/api/testes/enviar")
async def tests_send(payload: SendTestsInput) -> dict[str, object]:
    """Envia payloads sequencialmente e persiste os requests e responses."""
    if not settings.taxweb_auth_configured or not settings.taxweb_base_url:
        return JSONResponse(status_code=503, content={"erro": "TaxWeb não configurada", "detalhe": "Configure OAuth2 ou TAXREFORM_TOKEN e TAXWEB_BASE_URL para enviar."})
    if not payload.payloads:
        return JSONResponse(status_code=400, content={"erro": "Nenhum payload selecionado", "detalhe": "Selecione ao menos um payload para enviar."})
    records = [
        send_and_record(item.payload, payload.origem, item.chave_nf, payload.sql_versao_id, raw_data=item.dados_brutos)
        for item in payload.payloads
    ]
    return {"testes": records}


@app.get("/api/testes")
async def tests_list() -> list[dict[str, object]]:
    """Lista o histórico de testes para o grid."""
    return list_tests()


@app.get("/api/testes/{test_id}")
async def test_detail(test_id: int) -> dict[str, object]:
    """Retorna o detalhe completo de um teste."""
    detail = get_test_detail(test_id)
    if not detail:
        return JSONResponse(status_code=404, content={"erro": "Teste não encontrado", "detalhe": str(test_id)})
    return detail


@app.patch("/api/testes/{test_id}")
async def test_update(test_id: int, payload: TestUpdateInput) -> dict[str, object]:
    """Atualiza classificação manual e observação do histórico."""
    try:
        detail = update_test(test_id, payload.classificacao, payload.observacao)
    except ValueError as error:
        return JSONResponse(status_code=400, content={"erro": "Atualização inválida", "detalhe": str(error)})
    if not detail:
        return JSONResponse(status_code=404, content={"erro": "Teste não encontrado", "detalhe": str(test_id)})
    return detail


@app.get("/api/testes/{test_id}/arquivo/{file_type}")
async def test_file_download(test_id: int, file_type: str) -> FileResponse:
    """Baixa o payload ou response original de um teste."""
    path = get_file_path(test_id, file_type)
    if not path:
        raise HTTPException(status_code=404, detail={"erro": "Arquivo não encontrado", "detalhe": file_type})
    return FileResponse(path, media_type="application/json", filename=path.name)


@app.post("/api/testes/zip")
async def tests_zip(payload: ZipInput) -> StreamingResponse:
    """Baixa os artefatos dos testes selecionados em um zip."""
    if not payload.ids:
        raise HTTPException(status_code=400, detail={"erro": "Nenhum teste selecionado", "detalhe": "Informe ao menos um id."})
    from io import BytesIO

    filename, content = build_zip(payload.ids)
    return StreamingResponse(BytesIO(content), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/api/testes/{test_id}/comparar/{other_id}")
async def compare_tests(test_id: int, other_id: int) -> dict[str, object]:
    """Retorna dois testes completos para a visão de diff de responses."""
    left, right = get_test_detail(test_id), get_test_detail(other_id)
    if not left or not right:
        return JSONResponse(status_code=404, content={"erro": "Teste não encontrado", "detalhe": "Confira os dois identificadores."})
    return {"esquerda": left, "direita": right}


@app.post("/api/testes/{test_id}/reexecutar")
async def rerun_test(test_id: int) -> dict[str, object]:
    """Reenvia o mesmo payload mantendo a ligação com o teste original."""
    if not settings.taxweb_auth_configured or not settings.taxweb_base_url:
        return JSONResponse(status_code=503, content={"erro": "TaxWeb não configurada", "detalhe": "Configure OAuth2 ou TAXREFORM_TOKEN e TAXWEB_BASE_URL para reexecutar."})
    original = get_test_detail(test_id)
    if not original or not isinstance(original.get("payload"), dict):
        return JSONResponse(status_code=404, content={"erro": "Teste ou payload não encontrado", "detalhe": str(test_id)})
    record = send_and_record(
        original["payload"],
        str(original["origem"]),
        original.get("chave_nf"),
        original.get("sql_versao_id"),
        raw_data=original.get("dados_brutos"),
        observation=f"Reexecução do teste #{test_id}.",
    )
    return {"teste": record}


@app.post("/api/taxweb/token/renovar")
async def taxweb_token_refresh() -> dict[str, object]:
    """Força a obtenção de um novo token OAuth2 sem retornar o segredo."""
    try:
        auth_service.obter_token(force=True)
    except TaxWebAuthError as error:
        return JSONResponse(status_code=503, content={"erro": "autenticacao", "detalhe": str(error)})
    return auth_service.status()
