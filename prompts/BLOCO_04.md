# Bloco 04 — Execução Oracle → Payload

Pré-requisito: Bloco 03. Escopo: conexão Oracle, execução da query, agrupamento por nota, unflatten e preview dos payloads. Regras no §7.

## Tarefas

1. `app/servicos/oracle_client.py`: parse de `ORACLE_CONN` (`user/pass@dsn`), conexão `python-oracledb` thin, timeouts (10s conexão / 120s execução), guard-rails (somente SELECT/WITH, sem `;` interno). Rota `GET /api/oracle/ping` para testar conexão (usada na aba Configuração).
2. `app/servicos/payload_builder.py` — **coração do bloco**, independente de Oracle (recebe colunas + linhas, retorna payloads):
   - agrupar por `SLBNNF/SLBSER/SLDCT/SLN001` (se ausentes: nota única + aviso);
   - aplicar de_para na tradução alias → caminho oficial;
   - unflatten por `.`; caminhos `em_array=1` geram um elemento por linha (`cdItemDocFiscal` sequencial se não vier);
   - `NULL` omite chave; coerção de tipos pelo dicionário; datas → `yyyy-MM-dd`;
   - separar colunas não-`docfiscal.*` como "dados brutos";
   - aplicar `MAX_NOTAS` com aviso de truncamento.
3. Rota `POST /api/oracle/executar` (recebe `sql_versao_id` ou texto): revalida aliases (bloqueia se houver desconhecido), executa, monta payloads, retorna `{payloads, dados_brutos, avisos, total_notas, truncadas}`. Não envia nada à TaxWeb neste bloco.
4. UI na aba **Execução**: botão executar (com versão SQL selecionada), lista de notas retornadas com checkbox de seleção, preview do payload JSON de cada nota (árvore colapsável), aba/painel "Dados brutos" em tabela, e avisos (truncamento, nota única) em destaque. Botão "Enviar selecionados" fica **desabilitado** com tooltip "Bloco 05".
5. Testes (sem Oracle — fixtures de colunas/linhas simulando o retorno da query de referência): 1 nota com 2 itens gera 1 payload com array de 2; múltiplas notas geram múltiplos payloads; NULL omitido; truncamento em MAX_NOTAS; coerção número/string; dados brutos separados. Marcar teste de conexão real como `@pytest.mark.integracao`.

## Critérios de aceite

- Com `.env` configurado e VPN ok: executar a query de referência (filtro da NF 561366) retorna 1 payload correto no preview, com os campos aninhados de emitente/destinatário/itens e os valores divididos corretamente.
- Sem `ORACLE_CONN`: aba Execução mostra estado "Oracle não configurado" sem quebrar.
- `python -m pytest` verde; `STATUS.md` atualizado.
