# Bloco 06 — Histórico: grid, modal one-view, copy/download

Pré-requisito: Bloco 05. Escopo: aba Histórico completa. Regras no §10.

## Tarefas

1. Rotas: `GET /api/testes` (lista com resumo desnormalizado), `GET /api/testes/{id}` (detalhe: resumo + conteúdo dos arquivos payload/response + dados brutos se houver), `PATCH /api/testes/{id}` (classificação manual + observação), `GET /api/testes/{id}/arquivo/{tipo}` (download payload|response), `POST /api/testes/zip` (ids → zip com todos os arquivos, nome `callSovos_testes_<data>.zip`).
2. **Grid** Tabulator: colunas do §10, badges de classificação (verde/vermelho/cinza pendente), ordenação/filtro por coluna, filtro rápido por classificação (todos/sucesso/erro), seleção múltipla com "Baixar selecionados (zip)".
3. **Modal one-view** com abas:
   - **Resumo**: chave NF, endpoint, origem, versão SQL (nome + link que abre a versão na aba SQL), duração, toggle sucesso/erro (PATCH imediato, badge de "manual"), campo observação com salvar, e principais valores do response (vlICMS, vlBaseICMS, vlICMSST, vlIPI, vlPIS, vlCOFINS, `mensagens`, `calcSituacao` — omitir os ausentes);
   - **Request** / **Response**: visualizador JSON em árvore colapsável (implementação própria leve ou lib via CDN), com destaque de busca;
   - **Dados brutos**: tabela das linhas originais (quando origem=oracle).
   - Em cada aba: **Copiar** (clipboard, JSON formatado, toast de confirmação) e **Download**.
4. Reclassificação automática nunca sobrepõe classificação manual (garantir no PATCH e em qualquer reprocessamento).
5. Testes: rotas de listagem/detalhe/patch, geração do zip, e regra manual > auto.

## Critérios de aceite

- Grid lista os testes existentes, filtros funcionam, clique abre o modal com as 4 abas populadas.
- Copiar e download funcionam em Request e Response; zip de 2+ testes baixa com os arquivos corretos.
- Alterar classificação no modal reflete no grid imediatamente.
- `python -m pytest` verde; `STATUS.md` atualizado.
