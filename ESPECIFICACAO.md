# callSovos — Especificação Mestre

Ferramenta web local (Chrome) para testar o envio de documentos fiscais à API TaxWeb `/calctaxes`, com execução de SQL no JDE (Oracle), montagem automática do payload, validação contra o OpenAPI, histórico versionado de testes e mapeamento De/Para entre aliases da query e o schema oficial.

**Escopo desta fase**: somente o endpoint `POST /calctaxes`. (`calctaxesreform` fica para fase futura; o modelo de dados já prevê a coluna `endpoint` para não travar essa evolução.)

---

## 1. Arquitetura

```
Chrome ──► FastAPI (localhost:8000)
              │
              ├─ SQLite  callsovos.db          (histórico, versões, de_para, dicionário API)
              ├─ ./arquivos/                    (payload_<id>.json / response_<id>.json)
              ├─ python-oracledb (thin) ──► Oracle JDE   (execução da query)
              └─ httpx ──► https://CLIENTE.taxweb.com.br/taxgateway/webapi/taxrules/calctaxes
```

- Aplicação **mono-usuário, local**. Sem autenticação própria.
- O backend é proxy da TaxWeb (resolve CORS e mantém o token fora do navegador).

## 2. Estrutura de pastas

```
callSovos/
├── AGENTS.md
├── ESPECIFICACAO.md
├── STATUS.md                     # criado no bloco 01, atualizado a cada bloco
├── .env / .env.exemplo
├── requirements.txt
├── main.py                       # uvicorn entrypoint
├── app/
│   ├── config.py                 # leitura do .env
│   ├── db.py                     # conexão SQLite + migrações (schema versionado)
│   ├── rotas/                    # um módulo por área: sql.py, oracle.py, testes.py, dicionario.py, de_para.py
│   ├── servicos/                 # openapi_parser.py, alias_parser.py, payload_builder.py, taxweb_client.py, classificador.py
│   ├── static/                   # css, js
│   └── templates/                # index.html (SPA simples com abas)
├── arquivos/                     # payloads/responses gravados (gitignore)
├── referencia/
│   ├── openapi_taxgateway.json   # spec oficial TaxWeb (fonte do dicionário)
│   ├── consulta_vendas.sql       # query inicial (semente da 1ª versão no editor)
│   └── payload_exemplo.json      # payload de fallback manual (farelo de soja)
└── tests/
```

## 3. Configuração (.env)

| Variável | Exemplo | Uso |
|---|---|---|
| `ORACLE_USER` | `usuario_jde` | Usuário da conexão JDE. |
| `ORACLE_PASSWORD` | — | Senha da conexão JDE. Nunca logar ou expor. |
| `ORACLE_HOST` | `oracle.exemplo.local` | Host do banco Oracle. |
| `ORACLE_PORT` | `1521` | Porta do listener Oracle. |
| `ORACLE_DBNAME` | `ORCL` | Nome do serviço/banco Oracle. |
| `TAXREFORM_CLIENT_ID` | `cliente_taxweb` | Client ID OAuth2 para obtenção automática do token. |
| `TAXREFORM_CLIENT_SECRET` | — | Client secret OAuth2. Nunca logar ou expor. |
| `TAXWEB_TOKEN_URL` | `https://CLIENTE.taxweb.com.br/taxgateway/webapi/taxrules/oauth2/token` | Opcional; padrão `{TAXWEB_BASE_URL}/oauth2/token`. |
| `TAXREFORM_TOKEN` | `eyJ...` | Opcional: override manual para debug; quando preenchido, ignora OAuth2. |
| `TAXWEB_BASE_URL` | `https://CLIENTE.taxweb.com.br/taxgateway/webapi/taxrules` | Base da API. |
| `MAX_NOTAS` | `10` | Limite de notas fiscais por execução de query (padrão 10). |
| `PORTA` | `8000` | Porta do Uvicorn. |
| `ARQUIVOS_DIR` | `./arquivos` | Onde gravar payloads/responses. |

`config.py` valida na inicialização e loga (sem expor senha/token) o que está ausente. Ausência de qualquer variável Oracle **não impede** subir a aplicação — apenas desabilita a execução Oracle (fallback manual continua funcionando).

### 3.1 Rede e proxy corporativo

As chamadas HTTP externas da TaxWeb (OAuth2 e `/calctaxes`) seguem esta cadeia: `PROXY_URL`/`HTTPS_PROXY`/`HTTP_PROXY`, autodetecção do Windows (`urllib.request.getproxies()` e PAC), depois conexão direta. Oracle e o Uvicorn local não usam proxy.

| Variável | Padrão | Uso |
|---|---|---|
| `PROXY_MODE` | `auto` | `auto` aplica a cadeia completa; `env` usa só variáveis explícitas; `off` força conexão direta. |
| `PROXY_URL` | — | URL explícita do proxy HTTP. |
| `PROXY_USER` / `PROXY_PASS` | — | Credenciais Basic opcionais, nunca expostas em logs ou UI. |
| `NO_PROXY` | `localhost,127.0.0.1` | Hosts que sempre ignoram proxy; localhost é sempre preservado. |
| `PROXY_CA_BUNDLE` | — | Caminho de CA PEM corporativa para inspeção TLS. |
| `TLS_VERIFY` | `true` | `false` desliga a verificação TLS apenas para diagnóstico e gera alerta. |

Para proxy NTLM/Kerberos com SSO, use o `px` como proxy local e aponte `PROXY_URL` para `http://127.0.0.1:3128`. HTTP 407 retorna orientação segura no aplicativo.

## 4. Banco de dados (SQLite)

Migrações simples versionadas em `db.py` (tabela `schema_version`).

```sql
-- Versões do SQL
CREATE TABLE sql_versoes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nome TEXT NOT NULL,               -- ex.: "v3 - com CTE addr"
  descricao TEXT,
  conteudo TEXT NOT NULL,
  criado_em TEXT NOT NULL           -- ISO 8601
);

-- Dicionário oficial da API (gerado do OpenAPI)
CREATE TABLE api_atributos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  caminho TEXT NOT NULL UNIQUE,     -- ex.: "emitente.cnpj", "itensDocFiscal.prodItem.NCM"
  tipo TEXT NOT NULL,               -- string | number | integer | boolean | array | object
  enum_valores TEXT,                -- JSON array quando o spec define enum
  descricao TEXT,
  em_array INTEGER NOT NULL DEFAULT 0,  -- 1 se o caminho passa por itensDocFiscal (ou outro array)
  ativo INTEGER NOT NULL DEFAULT 1  -- 0 se sumiu numa re-sincronização do spec
);

CREATE TABLE api_spec_meta (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  hash_spec TEXT NOT NULL,          -- sha256 do arquivo openapi
  sincronizado_em TEXT NOT NULL,
  total_atributos INTEGER NOT NULL
);

-- De/Para: alias usado na query -> caminho oficial
CREATE TABLE de_para (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  alias_sql TEXT NOT NULL UNIQUE,   -- como aparece na query, sem prefixo docfiscal. (ex.: "emitente.cnpj_av")
  caminho_api TEXT NOT NULL,        -- caminho oficial em api_atributos
  origem TEXT NOT NULL DEFAULT 'manual',  -- manual | sugerido
  ativo INTEGER NOT NULL DEFAULT 1,
  criado_em TEXT NOT NULL
);

-- Histórico de testes
CREATE TABLE testes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  criado_em TEXT NOT NULL,
  endpoint TEXT NOT NULL DEFAULT 'calctaxes',
  origem TEXT NOT NULL,             -- oracle | manual
  sql_versao_id INTEGER REFERENCES sql_versoes(id),  -- null quando origem=manual
  chave_nf TEXT,                    -- "561366/55/NS/55752414" (SLBNNF/SLBSER/SLDCT/SLN001)
  resumo TEXT,                      -- JSON: {natureza, uf_emit, uf_dest, itens, vl_total, ...} p/ colunas do grid
  payload_arquivo TEXT NOT NULL,    -- caminho relativo em arquivos/
  response_arquivo TEXT,            -- null se a chamada nem completou
  http_status INTEGER,
  duracao_ms INTEGER,
  classificacao TEXT NOT NULL DEFAULT 'pendente',  -- sucesso | erro | pendente
  classificacao_origem TEXT NOT NULL DEFAULT 'auto',  -- auto | manual
  observacao TEXT
);
```

Payload e response completos ficam em **arquivos** (`arquivos/payload_<id>.json`, `arquivos/response_<id>.json`), não em colunas — o banco guarda caminhos e o `resumo` desnormalizado para o grid ficar rápido.

## 5. Dicionário da API (parser do OpenAPI)

- Fonte: `referencia/openapi_taxgateway.json` (OpenAPI 3.0.1, Tax Gateway API). O request de `/calctaxes` está tipado como `string` no spec, mas o conteúdo real é o schema **`DocFiscal`** — usar `components/schemas/DocFiscal` como raiz do dicionário (mesmo schema do response 200).
- Percorrer recursivamente: propriedades escalares viram caminhos folha; `$ref` (ex.: `Pessoa`, `CalcParam`) expande com prefixo; arrays de objetos (ex.: `itensDocFiscal` → `ItemDocFiscal`) expandem com `em_array=1`. Proteger contra ciclos (guardar refs visitados no caminho atual) e limitar profundidade a 6 níveis. A subárvore `NFe`, presente apenas na resposta, e propriedades marcadas como `writeOnly` não entram no dicionário de entrada. Ordem de grandeza esperada: **~1.079 caminhos folha ativos**.
- Sincronização na inicialização: se `sha256(arquivo) != api_spec_meta.hash_spec`, re-parsear. Atributos novos são inseridos; atributos que sumiram recebem `ativo=0` (nunca deletar — o de_para pode referenciá-los, e nesse caso a UI deve alertar).
- Endpoint interno `GET /api/dicionario?filtro=` para o painel navegável (árvore com busca, tipo e descrição).

## 6. Editor SQL, parser de aliases e validação

- CodeMirror 6, modo SQL, tema escuro compatível com Navy Imersivo.
- **Versões**: salvar cria registro em `sql_versoes` (nome obrigatório, descrição opcional). Lista lateral com restaurar e **comparar** (diff textual entre duas versões, lado a lado). Semente: na primeira execução, importar `referencia/consulta_vendas.sql` como "v1 - original".
- **Parser de aliases**: extrair da query todos os aliases entre aspas duplas iniciados por `docfiscal.` (regex sobre o texto; não é preciso um parser SQL completo). O alias interno = texto após `docfiscal.`.
- **Resolução de cada alias** (nesta ordem):
  1. match exato em `api_atributos.caminho` (ativo=1) → estado **ok** (verde);
  2. match em `de_para.alias_sql` (ativo=1) → estado **mapeado** (azul), payload usa `caminho_api`;
  3. sem match → estado **desconhecido** (amarelo), com até 5 sugestões por similaridade (`difflib.get_close_matches` sobre os caminhos, cutoff ~0.6; comparar também só o último segmento do caminho). Aceitar uma sugestão na UI grava em `de_para` com `origem='sugerido'`.
- Painel de validação sempre visível ao lado do editor: contadores (ok / mapeado / desconhecido) e lista clicável. **Bloquear execução no Oracle enquanto houver alias desconhecido** (o usuário pode resolver aceitando sugestão, criando de_para manual ou corrigindo a query).
- Validação de tipo no payload (aviso, não bloqueio): valor string onde o spec diz number etc.

## 7. Execução Oracle → Payload

- `python-oracledb` thin mode, usando `ORACLE_USER`, `ORACLE_PASSWORD`, `ORACLE_HOST`, `ORACLE_PORT` e `ORACLE_DBNAME`. Timeout de conexão 10s, de execução 120s. Conexão aberta por execução (sem pool).
- Guard-rails: rejeitar query com `;` interno (múltiplos statements) e comandos não-SELECT/WITH.
- **Limite de notas**: após executar, agrupar linhas pela chave da NF — colunas `SLBNNF, SLBSER, SLDCT, SLN001` (devem existir no SELECT; se ausentes, tratar o resultado inteiro como uma nota única e avisar). Se nº de notas > `MAX_NOTAS`, truncar para as primeiras `MAX_NOTAS` e avisar na UI quantas ficaram de fora.
- **Unflatten**: para cada nota, campos escalares (`emitente.*`, `destinatario.*`, raiz) saem da primeira linha do grupo; caminhos com `em_array=1` (ex.: `itensDocFiscal.*`) geram um elemento de array **por linha**, com `cdItemDocFiscal` sequencial (1..n) se não vier da query. Montar objeto aninhado por split em `.`.
- Conversões: `NULL` → omitir a chave do payload (não enviar null); números conforme tipo do dicionário (respeitando que os divisores /10000, /100, /1000 já vêm aplicados na query); datas Oracle → `yyyy-MM-dd`.
- Colunas fora do padrão `docfiscal.*` (ex.: `T0.*` de debug, e as próprias colunas de chave) **não entram no payload**, mas são retornadas ao front para a aba "Dados brutos".
- Resultado da execução: lista de payloads prontos (1 por nota) com preview antes do envio — o usuário escolhe enviar todos ou selecionar.

## 8. Envio e fallback manual

- `POST /api/testes/enviar` recebe `{payloads: [...], origem, sql_versao_id?}`. Antes do envio, o backend obtém Bearer token via OAuth2 `client_credentials` (cache em memória; renovação 60s antes da expiração). `TAXREFORM_TOKEN` opcional substitui OAuth2 para debug. Para cada payload: grava `payload_<id>.json`, chama a TaxWeb com `Authorization: Bearer` + `Accept/Content-Type: application/json`, timeout 60s, grava `response_<id>.json`, mede duração, registra em `testes`. Um HTTP 401 invalida o cache e dispara uma única repetição. Envio sequencial (sem paralelismo) — são no máx. 10.
- **Fallback manual**: aba "Payload manual" com editor JSON (CodeMirror, modo JSON) pré-carregado com `referencia/payload_exemplo.json`; valida JSON e tipos contra o dicionário antes de enviar; grava com `origem='manual'`.
- Falha de rede/timeout: registrar teste com `http_status=null`, `classificacao='erro'`, mensagem no response_arquivo `{"erro_local": "..."}`.

## 9. Classificação automática

`classificador.py` decide `sucesso`/`erro` na chegada do response:

1. `http_status` fora de 2xx → **erro**;
2. 2xx, mas corpo contém indicação de falha funcional → **erro**. Heurísticas (o response é um `DocFiscal`): campo `calcSituacao` com valor indicando falha; array `mensagens` não vazio contendo texto com `ERRO`/`EXCEPTION` (case-insensitive); corpo vazio ou não-JSON.
3. Caso contrário → **sucesso**.

Sempre `classificacao_origem='auto'`; o usuário pode sobrescrever no modal (vira `manual`, e re-classificação automática nunca sobrepõe manual). Estas heurísticas devem ficar isoladas e fáceis de ajustar — serão calibradas com responses reais no bloco 07.

## 10. Grid de histórico e modal

- **Tabulator** com colunas: id, data/hora, origem, chave NF, natureza, UF emit→dest, qtd itens, vl total, HTTP, duração, classificação (badge verde/vermelho/cinza), observação (truncada). Ordenação e filtro por coluna; filtro rápido por classificação. Paginação local (carregar tudo — volume é pequeno).
- Linha → **modal "one view"** com abas:
  - **Resumo**: chave da NF, endpoint, versão SQL usada (link), classificação com toggle sucesso/erro + campo observação (salvar via PATCH), principais valores calculados do response (vlICMS, vlBaseICMS, vlPIS, vlCOFINS, mensagens);
  - **Request** e **Response**: visualizador JSON em árvore colapsável;
  - **Dados brutos** (só origem=oracle): linhas originais da query.
- Em **cada aba**: botão **Copiar** (clipboard, JSON formatado) e **Download** (o .json do arquivo). No grid: seleção múltipla + "Baixar selecionados" (zip gerado pelo backend com payloads e responses).
- **Comparar testes** (bloco 07): selecionar 2 testes → diff dos responses lado a lado.

## 11. UI geral

SPA simples com navegação por abas no topo: **SQL** (editor + validação + dicionário) · **Execução** (resultado Oracle, preview de payloads, envio) · **Payload manual** · **Histórico** (grid) · **De/Para** (grid editável do mapeamento + export/import JSON) · **Configuração** (status das variáveis de ambiente, sync do dicionário, hash do spec).

Tema Navy Imersivo, Montserrat, tokens CSS. Toasts para feedback, nunca `alert()`.

## 12. Referências incluídas

- `referencia/openapi_taxgateway.json` — spec oficial (498 KB). Raiz do dicionário: `components/schemas/DocFiscal`.
- `referencia/consulta_vendas.sql` — query de vendas atual (CTE `addr` + F7611B/F76B12TE/F4101), semente do editor.
- `referencia/payload_exemplo.json` — payload validado manualmente (NF FT 127110/50, farelo de soja, MG→ES), semente do fallback manual.
