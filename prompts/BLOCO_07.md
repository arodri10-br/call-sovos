# Bloco 07 — Comparação de testes, calibração e polimento

Pré-requisito: Bloco 06. Escopo final: diff entre testes, ajustes com dados reais e acabamento.

## Tarefas

1. **Comparar testes**: no grid, com exatamente 2 selecionados, botão "Comparar" abre visão lado a lado dos responses com diff (campos alterados destacados, iguais colapsados por padrão). Útil p/ mesma NF em versões diferentes do SQL. Incluir cabeçalho com os metadados dos dois testes (data, versão SQL, classificação).
2. **Calibração do classificador**: revisar as heurísticas do §9 contra responses reais acumulados no histórico (pedir ao usuário exemplos de sucesso e de erro funcional antes de ajustar). Documentar as regras finais em comentário no `classificador.py`.
3. **Qualidade de vida**:
   - filtros do grid persistidos (localStorage);
   - atalho para reexecutar um teste (reenvia o mesmo payload como novo teste, linkando `observacao` ao original);
   - indicador de status Oracle/TaxWeb/token no topo da página (bolinhas verde/vermelho, via `/api/status` estendido);
   - contagem de testes por classificação na aba Histórico.
4. **Polimento visual**: revisar consistência do Navy Imersivo (tokens, espaçamentos, estados hover/focus, toasts), responsividade mínima para notebook 1366px, favicon e título.
5. **Documentação**: `README.md` final (instalação passo a passo no Windows/PowerShell, configuração do `.env`, uso de cada aba, troubleshooting: VPN, token expirado, Oracle thin). Revisar `.env.exemplo`. Marcar o projeto como concluído no `STATUS.md`.

## Critérios de aceite

- Diff entre dois testes da mesma NF destaca exatamente os campos que mudaram.
- Reexecutar teste funciona e mantém rastreabilidade.
- README permite instalar do zero numa máquina limpa.
- `python -m pytest` verde; `ruff check .` limpo.
