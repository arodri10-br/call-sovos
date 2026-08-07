# Bloco 09 — Dicionário: schema Sovos correto (excluir subtree NFe)

Pré-requisito: Bloco 02 (e idealmente 03, pois afeta a validação de aliases). Escopo: corrigir o dicionário `api_atributos` para refletir os atributos **Sovos/DocFiscal** do payload, e não o layout da NF-e embutido no schema.

## Contexto / diagnóstico

O schema `components/schemas/DocFiscal` do OpenAPI possui uma propriedade **`NFe`** (`$ref: #/components/schemas/NFe`) que expande o layout completo da Nota Fiscal eletrônica (`NFe.infNFe.ide.*`, `NFe.infNFe.det.imposto.ICMS10.*`, `NFe.infNFe.total.ICMSTot.*`, etc.). Esse subtree gera **692 caminhos de um total de ~1.771 (~40%)** e domina visualmente o dicionário — dando a impressão de que o dicionário "é da NFe".

Esses caminhos **não são atributos do payload Sovos**: são a representação do documento NFe que a TaxWeb devolve/embute. O vocabulário Sovos correto são os **~1.079 caminhos restantes** (`emitente.*`, `destinatario.*`, `itensDocFiscal.*`, `naturezaOperacao`, `vl*`, `calcParam.*`, etc.).

Além disso, o arquivo `referencia/openapi_taxgateway.json` deve ser substituído pelo arquivo de schema fornecido pelo usuário junto deste bloco (mesmo nome de arquivo). O mecanismo de sync por hash (bloco 02) deve detectar a troca automaticamente.

## Tarefas

1. **Substituir o spec**: sobrescrever `referencia/openapi_taxgateway.json` com o arquivo fornecido pelo usuário. Confirmar que o hash mudou (ou, se igual, seguir mesmo assim para o passo 2, forçando re-sync ao final).
2. **Exclusões configuráveis no parser** (`openapi_parser.py`):
   - criar uma lista `SUBTREES_EXCLUIDOS` (constante no topo do módulo, documentada) contendo, no mínimo: `NFe` (o subtree inteiro, a partir da raiz do DocFiscal);
   - excluir também propriedades marcadas `writeOnly: true` no spec (ex.: `tratamentoEspecial`, `allNaturezaOperacao`) — não fazem parte do payload de envio nem do response;
   - a exclusão deve valer para qualquer profundidade se o caminho começar com um dos prefixos da lista.
3. **Re-sincronização**: rodar o sync. Atributos que sumiram (todo o `NFe.*` e writeOnly) recebem `ativo=0` — não deletar. Esperado após o sync: **~1.079 atributos ativos**; validar essa ordem de grandeza num teste.
4. **De/Para**: verificar se existe algum `de_para` apontando para caminho agora `ativo=0`; se houver, listar no log e sinalizar na aba De/Para (comportamento já previsto no bloco 03 — apenas confirmar que funciona neste cenário real).
5. **UI do dicionário**: com o subtree NFe fora, a árvore deve abrir mostrando os grupos Sovos (emitente, destinatario, itensDocFiscal, calcParam, campos raiz `vl*`). Adicionar no painel um contador "N atributos (schema Sovos)" e a data/hash do spec sincronizado.
6. **Validação de aliases (regressão)**: revalidar a query de referência (`consulta_vendas.sql`) — todos os aliases dela devem continuar **ok/verde** (nenhum pertence ao subtree NFe). Incluir teste automatizado disso.
7. **Testes**: parser exclui `NFe.*` por completo; writeOnly excluídos; contagem ~1.079 (tolerância ±10%); caminhos Sovos conhecidos presentes (`emitente.cnpj`, `itensDocFiscal.prodItem.NCM`, `naturezaOperacao`, `vlICMS`); sync marca `NFe.*` antigos como `ativo=0` sem deletar.
8. Atualizar `ESPECIFICACAO.md` (§5: documentar a regra de exclusão e a contagem esperada) e `STATUS.md`.

## Critérios de aceite

- Busca por "cUF" ou "infNFe" no painel do dicionário não retorna nada (ativos); busca por "cnpj" retorna os caminhos Sovos de emitente/destinatario/etc.
- Query de referência valida 100% verde após a mudança.
- `api_atributos` com ~1.079 ativos e os antigos `NFe.*` presentes com `ativo=0`.
- `python -m pytest` verde; `STATUS.md` atualizado.

## Nota (fora do escopo, registrar em STATUS.md como pendência)

O response do `/calctaxes` ainda contém o objeto `NFe` — o modal de Response (bloco 06) continua exibindo-o normalmente, o que é correto. A exclusão vale apenas para o **dicionário de atributos** usado na validação/De-Para.
