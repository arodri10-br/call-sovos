# Status do projeto callSovos

Última atualização: 06/08/2026

| Bloco | Entrega | Status | Data |
|---|---|---|---|
| 01 | Fundação: estrutura, configuração, SQLite e casca da UI | **Concluído** | 06/08/2026 |
| 02 | Dicionário da API e parser do OpenAPI | Pendente | — |
| 03 | Editor SQL, versões e validação De/Para | Pendente | — |
| 04 | Execução Oracle e montagem do payload | Pendente | — |
| 05 | Envio à TaxWeb e fallback manual | Pendente | — |
| 06 | Histórico, grid, modal e download | Pendente | — |
| 07 | Diff entre testes, calibração e polimento | Pendente | — |

## Observações do Bloco 01

- Aplicação FastAPI sobe sem `.env`; variáveis ausentes são informadas no log.
- Migração 001 cria `schema_version` e as cinco tabelas da especificação.
- Endpoint `GET /api/status` não expõe valores de credenciais.
- Validados: `ruff check .`, compilação Python, casca web, endpoint de status e migração SQLite.
