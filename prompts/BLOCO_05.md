# Bloco 05 — Envio à TaxWeb e fallback manual

Pré-requisito: Bloco 04. Escopo: chamada real ao `/calctaxes`, gravação de arquivos, registro no histórico e aba de payload manual. Regras nos §8 e §9.

## Tarefas

1. `app/servicos/taxweb_client.py`: POST `{TAXWEB_BASE_URL}/calctaxes` com Bearer `TAXREFORM_TOKEN`, headers JSON, timeout 60s, medição de duração. Erros de rede/timeout retornam estrutura `{"erro_local": "..."}` sem exception vazar.
2. `app/servicos/classificador.py`: implementar §9 (status HTTP + heurísticas sobre o corpo DocFiscal: `calcSituacao`, `mensagens` com ERRO/EXCEPTION, corpo vazio/não-JSON). Isolado e coberto por testes com responses sintéticos.
3. Rota `POST /api/testes/enviar` (`{payloads[], origem, sql_versao_id?}`): sequencial; por payload grava `arquivos/payload_<id>.json`, chama a API, grava `arquivos/response_<id>.json`, classifica e insere em `testes` com `chave_nf` e `resumo` (natureza, UFs, qtd itens, vl total, item principal). Retorna os registros criados.
4. Habilitar o "Enviar selecionados" da aba Execução, com resultado inline (badge sucesso/erro por nota + link "ver no histórico" — o link pode só trocar de aba por enquanto).
5. Aba **Payload manual**: CodeMirror modo JSON pré-carregado com `referencia/payload_exemplo.json`, validação de JSON + aviso de tipos divergentes do dicionário, botão enviar (`origem='manual'`). Botões Copiar e Baixar o payload do editor.
6. Testes: classificador (2xx limpo = sucesso; 2xx com mensagem de erro = erro; 4xx/5xx = erro; timeout = erro com http_status null); gravação de arquivos e registro em `testes` mockando o client HTTP.

## Critérios de aceite

- Enviar o payload de exemplo pela aba manual (token válido) cria registro em `testes`, gera os dois arquivos em `arquivos/` e classifica corretamente.
- Fluxo completo Oracle → preview → enviar funciona de ponta a ponta para a NF de referência.
- Sem token configurado: botões de envio desabilitados com aviso claro (não erro em runtime).
- `python -m pytest` verde; `STATUS.md` atualizado.
