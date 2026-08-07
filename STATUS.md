# Status do projeto callSovos

Última atualização: 07/08/2026

| Bloco | Entrega | Status | Data |
|---|---|---|---|
| 01 | Fundação: estrutura, configuração, SQLite e casca da UI | **Concluído** | 06/08/2026 |
| 02 | Dicionário da API e parser do OpenAPI | **Concluído** | 06/08/2026 |
| 03 | Editor SQL, versões e validação De/Para | **Concluído** | 07/08/2026 |
| 04 | Execução Oracle e montagem do payload | **Concluído** | 07/08/2026 |
| 05 | Envio à TaxWeb e fallback manual | **Concluído** | 07/08/2026 |
| 06 | Histórico, grid, modal e download | **Concluído** | 07/08/2026 |
| 07 | Diff entre testes, calibração e polimento | Em calibração | 07/08/2026 |
| 08 | Autenticação OAuth2 client_credentials | **Concluído** | 07/08/2026 |
| 09 | Correção do dicionário de atributos de entrada | **Concluído** | 07/08/2026 |
| 10 | Proxy corporativo, PAC e TLS | **Concluído** | 07/08/2026 |

## Observações do Bloco 01

- Aplicação FastAPI sobe sem `.env`; variáveis ausentes são informadas no log.
- Migração 001 cria `schema_version` e as cinco tabelas da especificação.
- Endpoint `GET /api/status` não expõe valores de credenciais.
- Validados: `ruff check .`, compilação Python, casca web, endpoint de status e migração SQLite.

## Observações do Bloco 02

- Parser DocFiscal implementado com expansão de referências, arrays, proteção de ciclos e limite de profundidade.
- Sincronização por SHA-256 popula `api_atributos`, inativa caminhos ausentes e é idempotente.
- Painel navegável do dicionário e busca por caminho/descrição adicionados à aba SQL.
- Validados: `python -m pytest -q` (3 testes), startup com 1.595 atributos, busca por `cnpj` e re-sync forçado.

## Observações do Bloco 03

- Editor CodeMirror SQL via CDN com seed automático `v1 - original`, carregamento e comparação de versões.
- Parser extrai aliases `docfiscal.*` e chaves NF; query de referência contém 35 aliases distintos.
- Validação implementa estados ok, mapeado e desconhecido, com sugestões por similaridade.
- CRUD e importação/exportação idempotente do cadastro De/Para implementados.
- Validados: `python -m pytest -q` (6 testes), `ruff check .` e endpoints HTTP de versões, validação e De/Para.

## Observações do Bloco 04

- Cliente Oracle thin implementado com guard-rails para SELECT/WITH, timeout de conexão e execução, além de ping seguro.
- Builder independente do Oracle agrupa notas, monta objetos aninhados, itens, coerções, dados brutos e avisos de truncamento.
- Aba Execução exibe status da conexão, preview dos payloads, dados brutos e botão de envio desabilitado até o Bloco 05.
- Validados: `python -m pytest -q` (10 testes), `ruff check .`, ping Oracle real e execução somente leitura da query de referência atual (1 payload gerado).

## Observações do Bloco 05

- Cliente TaxWeb implementado com timeout de 60s, Bearer token somente no backend e erros locais persistidos sem vazar exceções.
- Requests e responses são gravados em `arquivos/` e registrados em `testes` com resumo e classificação automática.
- Envio sequencial da aba Execução e fallback de payload manual com editor JSON, validação de tipos, cópia e download.
- Sem `TAXREFORM_TOKEN`, os botões e a rota de envio permanecem bloqueados com mensagem clara.
- Validados: `python -m pytest -q` (13 testes, 1 integração pulada), `ruff check .` e rotas manuais.

## Observações do Bloco 06

- Histórico com listagem, detalhe, classificação/observação manual, downloads individuais e ZIP de múltiplos testes.
- Dados brutos de execuções Oracle são preservados como `raw_<id>.json` e exibidos no modal quando disponíveis.
- Grid Tabulator inclui filtro por classificação, seleção múltipla e badges; modal possui abas Resumo, Request, Response e Dados brutos.
- Validados: `python -m pytest -q` (16 testes, 1 integração pulada), `ruff check .` e rotas do histórico.

## Observações do Bloco 07

- Diff de responses, reexecução rastreável, indicadores de serviço, filtros persistidos e polimento visual implementados.
- README final e `.env.exemplo` revisados.
- A classificação mantém as regras baseline documentadas; aguarda exemplos reais sanitizados de sucesso e erro funcional para calibração final.
- Validados: `python -m pytest -q` (18 testes, 1 integração pulada), `ruff check .` e rotas finais.

## Observações do Bloco 08

- OAuth2 client_credentials com cache em memória, lock de concorrência, margem de expiração e override manual opcional implementado.
- Um HTTP 401 do calctaxes invalida o cache e faz uma única nova tentativa com token renovado.
- Status e botão de renovação exibem apenas estado seguro da autenticação, sem expor token ou segredo.
- Validados: `python -m pytest -q` (23 testes, 1 integração pulada), `ruff check .` e renovação OAuth2 real sem envio de payload.

## Observações do Bloco 09

- O dicionário passou a excluir a subárvore de resposta `NFe` e propriedades `writeOnly`, mantendo somente atributos apropriados para o payload de entrada.
- A ressincronização inativa caminhos removidos sem apagar registros; mapeamentos De/Para que apontam para esses caminhos passam a gerar aviso no log.
- A interface informa a contagem do schema e a data/hash da última sincronização.
- Validados: ressincronização forçada com 1.068 atributos ativos, `ruff check .` e `python -m pytest -q` (26 testes aprovados, 1 integração pulada).

## Observações do Bloco 10

- Chamadas OAuth2 e `/calctaxes` passaram a resolver proxy por configuração explícita, configurações Windows/PAC ou conexão direta, sem afetar Oracle e Uvicorn local.
- A aba Configuração exibe diagnóstico seguro de rede/proxy e oferece teste de conectividade à TaxWeb, com orientação específica para HTTP 407.
- TLS corporativo aceita CA PEM e alerta quando `TLS_VERIFY=false` é usado apenas para diagnóstico.
- Validados: `pypac` instalado, `ruff check .` e `python -m pytest -q` (30 testes aprovados, 1 integração pulada).
