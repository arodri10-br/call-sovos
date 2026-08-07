# Bloco 08 — Autenticação OAuth2 (client_credentials)

Pré-requisito: Bloco 05. Escopo: substituir o token fixo (`TAXREFORM_TOKEN`) pela obtenção automática de token via OAuth2 client_credentials, com cache e renovação. Atualizar `ESPECIFICACAO.md` (§3 e §8) e `.env.exemplo` ao final.

## Contexto

Hoje o backend lê `TAXREFORM_TOKEN` do ambiente e o usa como Bearer. O token expira, obrigando o usuário a rodar um script manual. A TaxWeb expõe `POST {TAXWEB_BASE_URL}/oauth2/token` que recebe **form-urlencoded** (não JSON):

```
grant_type=client_credentials&client_id=...&client_secret=...
```

Resposta: JSON com `access_token` (e possivelmente `expires_in`, em segundos). Referência de comportamento (script manual atual do usuário, a ser aposentado):

```powershell
Invoke-RestMethod -Method Post -Uri $TokenUrl -ContentType "application/x-www-form-urlencoded" -Body @{
    grant_type = "client_credentials"; client_id = $ClientId; client_secret = $ClientSecret
}
```

## Tarefas

1. **Novas variáveis no `.env`** (validar em `config.py`):
   - `TAXREFORM_CLIENT_ID` e `TAXREFORM_CLIENT_SECRET` (obrigatórias para envio);
   - `TAXWEB_TOKEN_URL` (opcional; default = `{TAXWEB_BASE_URL}/oauth2/token`);
   - `TAXREFORM_TOKEN` passa a ser **opcional** e funciona como override manual: se presente, é usado diretamente e o fluxo OAuth é ignorado (útil para debug). Documentar isso no `.env.exemplo`.
2. **`app/servicos/taxweb_auth.py`**: serviço de token com:
   - `obter_token()`: retorna token do cache se válido; senão faz o POST form-urlencoded e armazena em memória (token + instante de expiração). Se `expires_in` vier na resposta, expira 60s antes por margem; se não vier, assumir TTL conservador de 30 minutos;
   - thread-safe (lock) para evitar requisições concorrentes de token;
   - nunca logar client_secret nem o token; logar apenas "token obtido, expira em Xs";
   - erros do endpoint de token (401, rede) retornam erro claro distinto de erro do calctaxes: `{"erro": "autenticacao", "detalhe": ...}`.
3. **Integração no `taxweb_client.py`**: antes de cada envio, obter token do serviço. Se o `/calctaxes` responder **401**, invalidar o cache, obter token novo e repetir a chamada **uma única vez**; se falhar de novo, registrar o teste como erro de autenticação.
4. **UI**: na aba Configuração, mostrar o estado da autenticação (client_id configurado? token em cache válido? expira quando?) e um botão "Renovar token" (força novo POST). No indicador de status do topo (bloco 07), a bolinha TaxWeb passa a refletir também a autenticação.
5. **Testes** (mockando HTTP): cache hit/miss, expiração com margem de 60s, retry único em 401, override por `TAXREFORM_TOKEN`, concorrência (duas chamadas simultâneas geram um único POST de token), content-type form-urlencoded correto no request.
6. Atualizar `ESPECIFICACAO.md` (§3 tabela de env, §8 envio), `README.md` (tabela do .env e troubleshooting: trocar "token expirado" por instrução de configurar client_id/secret) e `STATUS.md`.

## Critérios de aceite

- Com apenas `TAXREFORM_CLIENT_ID`/`TAXREFORM_CLIENT_SECRET` no `.env` (sem `TAXREFORM_TOKEN`), o envio de um payload funciona de ponta a ponta, obtendo o token automaticamente.
- Dois envios seguidos fazem apenas 1 requisição de token (verificável no log).
- Forçar um token inválido no cache → o envio se recupera sozinho via retry 401.
- `python -m pytest` verde; `STATUS.md` atualizado.
