# Bloco 03 — Editor SQL, versões e validação De/Para

Pré-requisito: Bloco 02. Escopo: aba SQL completa (editor, versionamento, parser de aliases, fluxo verde/azul/amarelo) e aba De/Para. Regras nos §6 e §4 (tabelas `sql_versoes` e `de_para`).

## Tarefas

1. **Editor**: CodeMirror 6 via CDN, modo SQL, tema escuro alinhado ao Navy Imersivo, numeração de linhas, busca (Ctrl+F).
2. **Versões**: rotas CRUD (`GET/POST /api/sql/versoes`, `GET /api/sql/versoes/{id}`); salvar exige nome. Lista lateral de versões (nome, data) com ações carregar e comparar (diff textual lado a lado entre duas versões selecionadas — lib de diff via CDN). Seed: se `sql_versoes` vazia, importar `referencia/consulta_vendas.sql` como "v1 - original".
3. **Parser de aliases** (`app/servicos/alias_parser.py`): extrai da query os aliases `"docfiscal.*"` (entre aspas duplas) e as colunas de chave NF presentes. Retorna lista de aliases com posição (linha) para a UI destacar.
4. **Resolução** (`POST /api/sql/validar` recebendo o texto da query): para cada alias, aplicar a ordem do §6 (exato → de_para → sugestões via `difflib`). Resposta: lista com estado (`ok|mapeado|desconhecido`), caminho resolvido e sugestões.
5. **UI de validação**: painel com contadores e lista por estado; alias desconhecido mostra sugestões clicáveis — aceitar grava no de_para (`origem='sugerido'`) e revalida. Destaque visual das linhas com problema no editor (gutter marker amarelo).
6. **Aba De/Para**: grid editável (Tabulator) sobre CRUD `GET/POST/PATCH/DELETE /api/depara`; validação de que `caminho_api` existe em `api_atributos`; alerta visual quando referenciar atributo `ativo=0`; botões exportar/importar JSON (import faz merge por `alias_sql`, sem duplicar).
7. Testes: extração de aliases da query de referência (contagem exata dos `docfiscal.*` dela), resolução nos três estados, sugestão para um typo proposital (`cdAtividade` → `cdAtividadeEconomica`), import de de_para idempotente.

## Critérios de aceite

- Abrir a aba SQL mostra a v1 carregada; validar a query de referência resulta em todos os aliases **ok** (eles seguem o schema) — e introduzir um typo gera amarelo com sugestão correta, que ao ser aceita vira azul.
- Diff entre duas versões funciona.
- `python -m pytest` verde; `STATUS.md` atualizado.
