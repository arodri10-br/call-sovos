# Bloco 02 — Dicionário da API (parser do OpenAPI)

Pré-requisito: Bloco 01 concluído. Escopo: transformar o spec OpenAPI no dicionário `api_atributos`, com sincronização por hash, e o painel navegável na UI. Regras detalhadas no §5 da especificação.

## Tarefas

1. `app/servicos/openapi_parser.py`: carrega `referencia/openapi_taxgateway.json`, parte de `components/schemas/DocFiscal` e gera a lista de caminhos folha com tipo, enum, descrição e `em_array`. Requisitos:
   - expansão recursiva de `$ref` e arrays de objetos, com proteção contra ciclo (refs visitados no caminho atual) e profundidade máxima 6;
   - resultado determinístico (ordenar por caminho);
   - esperado: ~1.400 caminhos (validar ordem de grandeza num teste).
2. Sincronização em `app/servicos/` chamada na inicialização do app: compara sha256 do arquivo com `api_spec_meta`; se mudou, upsert em `api_atributos` (novos inserem, ausentes viram `ativo=0`, existentes atualizam tipo/descrição) e atualiza `api_spec_meta`.
3. Rotas: `GET /api/dicionario?filtro=texto` (busca por substring no caminho e na descrição, máx. 200 resultados) e `POST /api/dicionario/sync` (força re-sincronização).
4. UI na aba **SQL** (área lateral direita, que no bloco 03 conviverá com o editor): painel "Dicionário DocFiscal" com campo de busca e árvore colapsável (agrupar por segmento do caminho); cada folha mostra tipo e, em hover/click, descrição e enum. Botão de re-sync na aba Configuração, exibindo hash e data da última sincronização.
5. Testes: parser (contagem, presença de caminhos conhecidos como `emitente.cnpj`, `itensDocFiscal.prodItem.NCM`, `itensDocFiscal.vlUnitario` com `em_array=1`, tipos corretos), ciclo não explode, sync idempotente.

## Critérios de aceite

- Primeira subida popula `api_atributos`; segunda subida não re-parseia (hash igual, verificável no log).
- Busca por "cnpj" no painel retorna os caminhos de emitente/destinatário/etc.
- `python -m pytest` verde.
- `STATUS.md` atualizado.
