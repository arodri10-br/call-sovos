# callSovos — Convenções do Projeto (AGENTS.md)

Ferramenta local de testes da API TaxWeb `/calctaxes` (projeto Reforma Tributária / CLIENTE).
Pipeline: **SQL (JDE/Oracle) → payload DocFiscal → API → histórico de testes**.

## Regras gerais

- **Idioma**: código com identificadores em inglês; comentários, docstrings, mensagens de UI e commits em **português (pt-BR)**.
- **Ambiente**: Windows. Nunca usar comandos bash em instruções ao usuário — sempre PowerShell. Caminho do projeto: `C:\projetos\web\callSovos`.
- **Trabalhe em blocos**: implemente somente o escopo do bloco solicitado (prompts em `prompts/BLOCO_NN.md`). Não antecipe blocos futuros. Ao concluir, atualize o `STATUS.md` (crie no bloco 01) marcando o bloco como concluído com data e observações.
- **Fonte da verdade**: `ESPECIFICACAO.md`. Em caso de conflito entre um prompt de bloco e a especificação, pergunte antes de decidir.
- **Não commitar**: `.env`, `callsovos.db`, pasta `arquivos/`. Manter `.env.exemplo` sempre atualizado.

## Stack

- **Backend**: Python 3.11+, FastAPI + Uvicorn, SQLite (stdlib `sqlite3`), `python-oracledb` (thin mode, sem Oracle Client), `httpx` para chamadas à TaxWeb, `python-dotenv`.
- **Frontend**: HTML/CSS/JS vanilla servido pelo FastAPI (`app/static/` + `app/templates/`), sem build step. Libs via CDN: CodeMirror 6 (SQL + JSON), Tabulator (grid), biblioteca de diff para comparações.
- **Sem frameworks pesados no front** (React/Vue): a ferramenta é utilitária e mono-usuário.

## Estilo de código

- Python: `ruff` como linter/formatter, type hints em todas as funções públicas, rotas com response models Pydantic.
- Rotas da API interna sob `/api/*`, JSON em snake_case.
- Erros do backend sempre retornam `{"erro": "...", "detalhe": "..."}` com HTTP status adequado — o front exibe em toast, nunca alert().
- Datas em ISO 8601 no banco e na API interna; exibição em `dd/mm/aaaa hh:mm` no front.

## Segurança

- Credenciais **somente** em variáveis de ambiente / `.env` (ver `ESPECIFICACAO.md` §3). Nunca logar token, senha ou connection string completa.
- O token TaxWeb nunca chega ao navegador: o front chama `/api/testes/enviar` e o backend faz o POST externo.
- SQL executado no Oracle é o que o usuário escreveu (ferramenta interna de dev) — mas a conexão deve ser somente leitura e proibir múltiplos statements (`;` no meio) por segurança básica.

## Visual

- Tema **Navy Imersivo** (padrão Actionsys): fundo navy escuro, tipografia Montserrat, acentos em tons claros. Reutilizar a lógica de tokens (`tokens.css`) já adotada nos demais produtos.
- Interface em pt-BR, densa mas legível — usuário é desenvolvedor/analista fiscal.

## Testes

- `pytest` para: parser de aliases, unflatten/agrupamento de itens, resolução de_para, parser do OpenAPI e classificação automática. Rodar com `python -m pytest` a partir da raiz.
- Testes que dependem de Oracle ou da API TaxWeb devem ser marcados `@pytest.mark.integracao` e pulados por padrão.
