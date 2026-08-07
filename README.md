# callSovos

Ferramenta web local para testar o envio de documentos fiscais à API TaxWeb **`/calctaxes`** (projeto Reforma Tributária para JDE E1).

Pipeline completo: **SQL (JDE/Oracle) → payload DocFiscal → API TaxWeb → histórico de testes**, com editor SQL versionado, validação dos aliases contra o OpenAPI oficial, mapeamento De/Para, grid de histórico com modal one-view e classificação sucesso/erro.

> Aplicação **mono-usuário e local** — roda na sua máquina, abre no Chrome, e o token/credenciais nunca chegam ao navegador.

## Stack

- **Backend**: Python 3.11+ · FastAPI · SQLite · `python-oracledb` (thin, sem Oracle Client) · httpx
- **Frontend**: HTML/CSS/JS vanilla · CodeMirror 6 (SQL/JSON) · Tabulator (grids) · tema Navy Imersivo

## Instalação (Windows / PowerShell)

```powershell
cd C:\projetos\Cargill\Sovos\CallSovos

# 1. Ambiente virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Dependências
pip install -r requirements.txt

# 3. Configuração
Copy-Item .env.exemplo .env
# Edite o .env com suas credenciais (ver tabela abaixo)

# 4. Subir a aplicação
python -m uvicorn main:app --port 8000
```

Abra **http://localhost:8000** no Chrome.

## Configuração (.env)

| Variável | Exemplo | Descrição |
|---|---|---|
| `ORACLE_USER` / `ORACLE_PASSWORD` | — | Credenciais da conexão JDE. Nunca versione valores preenchidos. |
| `ORACLE_HOST` | `db.exemplo.local` | Host do banco Oracle. |
| `ORACLE_PORT` | `1521` | Porta do listener Oracle. |
| `ORACLE_DBNAME` | `ORCL` | Nome do serviço/banco Oracle. |
| `TAXREFORM_CLIENT_ID` | `cliente_taxweb` | Client ID OAuth2. Obrigatório para envio automático. |
| `TAXREFORM_CLIENT_SECRET` | — | Client secret OAuth2. Nunca versione este valor. |
| `TAXWEB_TOKEN_URL` | `https://.../oauth2/token` | Opcional; por padrão usa `{TAXWEB_BASE_URL}/oauth2/token`. |
| `TAXREFORM_TOKEN` | `eyJ...` | Opcional: override manual para debug; ignora OAuth2 quando preenchido. |
| `TAXWEB_BASE_URL` | `https://CLIENTE.taxweb.com.br/taxgateway/webapi/taxrules` | Base da API. |
| `MAX_NOTAS` | `10` | Limite de notas fiscais por execução de query. |
| `PORTA` | `8000` | Porta do servidor local. |
| `ARQUIVOS_DIR` | `./arquivos` | Pasta onde payloads/responses são gravados. |
| `PROXY_MODE` | `auto` | `auto` detecta proxy Windows/PAC; `env` usa só configuração explícita; `off` força conexão direta. |
| `PROXY_URL` | `http://proxy.empresa.com:8080` | Proxy explícito; também aceita `HTTPS_PROXY`/`HTTP_PROXY`. |
| `PROXY_USER` / `PROXY_PASS` | — | Credenciais Basic opcionais; nunca são exibidas. |
| `NO_PROXY` | `localhost,127.0.0.1` | Hosts que não passam pelo proxy. |
| `PROXY_CA_BUNDLE` | `C:\certificados\ca.pem` | CA corporativa para inspeção TLS. |
| `TLS_VERIFY` | `true` | Use `false` apenas para diagnóstico de TLS. |

⚠️ **Nunca versione** `.env`, `callsovos.db` nem a pasta `arquivos/` — o `.gitignore` já cuida disso.

## Uso (abas da aplicação)

1. **SQL** — edite a query com destaque de sintaxe, salve versões nomeadas e compare (diff). O validador confere cada alias `"docfiscal.*"` contra o schema oficial: 🟢 ok · 🔵 mapeado via De/Para · 🟡 desconhecido (com sugestões clicáveis).
2. **Execução** — roda a query no Oracle, agrupa as linhas por nota fiscal (chave SLBNNF/SLBSER/SLDCT/SLN001), monta os payloads automaticamente e mostra o preview antes do envio.
3. **Payload manual** — cole/edite um JSON e envie direto, sem Oracle (fallback).
4. **Histórico** — grid de todos os testes com filtro persistido; clique abre o modal com abas Resumo · Request · Response · Dados brutos, botões **Copiar** e **Download** em cada aba, classificação sucesso/erro (automática, com override manual), observações e reexecução. Selecione exatamente dois testes para comparar os responses campo a campo, ou vários para baixar em ZIP.
5. **De/Para** — mantenha o mapeamento alias↔schema (export/import JSON).
6. **Configuração** — status das variáveis, ping no Oracle, sincronização do dicionário OpenAPI, diagnóstico de rede/proxy e teste de conectividade TaxWeb.

## Estrutura do projeto

```
callSovos/
├── AGENTS.md            # Convenções para o agente de código (Codex)
├── ESPECIFICACAO.md     # Especificação mestre (fonte da verdade)
├── STATUS.md            # Progresso dos blocos 01–07
├── prompts/             # Prompts de cada sprint/bloco
├── referencia/          # OpenAPI TaxWeb, query de vendas, payload exemplo
├── app/                 # Backend FastAPI (rotas, serviços, static, templates)
├── arquivos/            # Payloads/responses gerados (não versionado)
└── tests/               # pytest
```

## Desenvolvimento em blocos

O projeto é construído em 7 sprints (`prompts/BLOCO_01.md` a `BLOCO_07.md`), cada um com escopo fechado e critérios de aceite. Cole o conteúdo do bloco no agente de código e valide os critérios antes de avançar. Progresso registrado em `STATUS.md`.

| Bloco | Entrega |
|---|---|
| 01 | Fundação: estrutura, .env, SQLite, casca da UI |
| 02 | Dicionário da API (parser do OpenAPI) |
| 03 | Editor SQL, versões e validação De/Para |
| 04 | Execução Oracle → montagem do payload |
| 05 | Envio à TaxWeb + fallback manual |
| 06 | Histórico: grid, modal, copy/download/zip |
| 07 | Diff entre testes, calibração e polimento |

## Testes

```powershell
python -m pytest          # unitários
python -m pytest -m integracao   # exigem Oracle/TaxWeb reais (pulados por padrão)
```

## Troubleshooting

- **Erro de conexão Oracle**: confira VPN, usuário, senha, host, porta e nome do serviço Oracle.
- **HTTP 401 da TaxWeb**: confira `TAXREFORM_CLIENT_ID` e `TAXREFORM_CLIENT_SECRET`. O aplicativo renova o token automaticamente e tenta o envio uma vez mais.
- **HTTP 407 do proxy**: configure `PROXY_USER` e `PROXY_PASS` se o proxy aceitar Basic. Para SSO Windows (NTLM/Kerberos), baixe o executável [px](https://github.com/genotrance/px/releases), execute `px --save` e configure `PROXY_URL=http://127.0.0.1:3128`. O px pode ser instalado como serviço opcional conforme a documentação do projeto.
- **Erro de certificado/TLS**: prefira informar `PROXY_CA_BUNDLE=C:\caminho\ca-corporativa.pem`. Use `TLS_VERIFY=false` somente para diagnosticar a causa e volte a `true` em seguida.
- **"Oracle não configurado"**: alguma variável `ORACLE_*` está ausente no `.env`; use a aba Payload manual enquanto isso.
- **Alias amarelo no validador**: o nome não existe no schema DocFiscal — aceite uma sugestão (grava no De/Para) ou corrija a query.
- **Envio desabilitado**: configure `TAXREFORM_CLIENT_ID` e `TAXREFORM_CLIENT_SECRET` (ou o override `TAXREFORM_TOKEN`), além de `TAXWEB_BASE_URL`; o indicador no topo mostra Oracle, TaxWeb e OAuth.
- **Oracle thin**: não instale Oracle Client. Verifique VPN, host, porta e `ORACLE_DBNAME`; a dependência `oracledb` é instalada com `pip install -r requirements.txt`.
