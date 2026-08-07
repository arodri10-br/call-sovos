# Bloco 01 — Fundação

Leia `AGENTS.md` e `ESPECIFICACAO.md` antes de começar. Escopo deste bloco: estrutura do projeto, configuração, banco e casca da aplicação. **Não** implemente parser do OpenAPI, editor SQL, Oracle nem envio — isso vem nos blocos seguintes.

## Tarefas

1. Criar a estrutura de pastas conforme §2 da especificação, `requirements.txt` (fastapi, uvicorn, httpx, python-dotenv, oracledb, pytest, ruff) e `.gitignore` (`.env`, `callsovos.db`, `arquivos/`, `__pycache__`, `.venv`).
2. `app/config.py`: carregar `.env` (§3), validar presença das variáveis, expor objeto de configuração tipado. Criar `.env.exemplo` completo e comentado. Ausência de `ORACLE_CONN` não derruba a aplicação.
3. `app/db.py`: conexão SQLite + sistema de migração simples com `schema_version`. Migração 001 cria **todas** as tabelas do §4.
4. `main.py`: sobe FastAPI + arquivos estáticos + `index.html`. Rota `GET /api/status` retornando: versão da app, variáveis configuradas (booleano por variável, sem valores), banco ok, contagem de registros por tabela.
5. `index.html` + CSS base: layout com as 6 abas do §11 (conteúdo placeholder), tema Navy Imersivo com Montserrat (Google Fonts) e tokens CSS em `static/css/tokens.css` (criar tokens coerentes: fundo navy, superfícies, texto, acento, estados sucesso/erro/aviso). Aba **Configuração** funcional: consome `/api/status` e exibe o painel.
6. Criar `STATUS.md` com a lista dos blocos 01–07 e marcar este como concluído ao final.

## Critérios de aceite

- `python -m uvicorn main:app` sobe sem `.env` presente (com avisos no log).
- `http://localhost:8000` abre a casca com as 6 abas e a aba Configuração mostra o status real.
- `callsovos.db` criado com as 6 tabelas + `schema_version`.
- `ruff check .` sem erros.
