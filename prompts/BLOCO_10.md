# Bloco 10 — Proxy corporativo (configuração via .env + autodetecção do Windows)

Pré-requisito: Bloco 08 (todas as chamadas HTTP de saída já centralizadas em `taxweb_auth.py` e `taxweb_client.py`). Escopo: fazer as chamadas à TaxWeb (token e /calctaxes) funcionarem atrás de proxy corporativo, com configuração explícita no `.env` e, na ausência dela, autodetecção do proxy do sistema Windows (o mesmo que o Chrome usa). Atualizar `ESPECIFICACAO.md`, `.env.exemplo`, `README.md` e `STATUS.md` ao final.

## Contexto

O Chrome acessa a TaxWeb normalmente porque usa as configurações de proxy do **sistema Windows** (registro/WinINET, incl. PAC) e autentica no proxy via SSO (SSPI/NTLM/Kerberos) com as credenciais do usuário logado. Python não faz isso sozinho: o httpx só usa proxy se instruído. Este bloco implementa uma cadeia de resolução que imita o comportamento do Chrome tanto quanto possível sem digitar senha, e cai para configuração explícita quando não der.

Importante: o proxy afeta **somente** as chamadas HTTP de saída (token e calctaxes). A conexão Oracle (`python-oracledb`) NÃO passa por proxy HTTP — não tocar nela. O servidor local (uvicorn em localhost) também não é afetado.

## Cadeia de resolução do proxy (ordem)

1. **`.env` explícito** (maior prioridade):
   - `PROXY_URL` (ex.: `http://proxy.empresa.com:8080`). Aceitar também os padrões `HTTPS_PROXY`/`HTTP_PROXY` se `PROXY_URL` ausente;
   - `PROXY_USER` / `PROXY_PASS` (opcionais — para proxies com autenticação Basic; injetar na URL de forma segura, nunca logar);
   - `NO_PROXY` (lista separada por vírgula; garantir que `localhost,127.0.0.1` esteja sempre incluído).
2. **Autodetecção do Windows** (se nada explícito): ler as configurações do sistema — em Python, `urllib.request.getproxies()` já lê o registro do Windows (`HKCU\...\Internet Settings`: ProxyEnable/ProxyServer/ProxyOverride). Adicionalmente:
   - se houver `AutoConfigURL` (PAC), usar a lib **pypac** para resolver o proxy correto para a URL da TaxWeb (adicionar `pypac` ao requirements; falha do PAC não pode derrubar o app — logar e seguir a cadeia);
   - registrar no log qual proxy foi detectado e por qual mecanismo.
3. **Conexão direta** (sem proxy) se nada for detectado.

`PROXY_MODE` no `.env` controla a cadeia: `auto` (default, cadeia completa), `env` (só passo 1), `off` (força direto — útil para diagnosticar).

## Autenticação NTLM/Kerberos (o caso "igual ao Chrome")

httpx não suporta NTLM/Negotiate nativamente. Não implementar SSPI na mão. Em vez disso:

- Se o proxy detectado responder **407 Proxy Authentication Required** e não houver `PROXY_USER`/`PROXY_PASS`, exibir na UI um erro orientando as duas saídas documentadas no README:
  a) configurar `PROXY_USER`/`PROXY_PASS` no `.env` (se o proxy aceitar Basic);
  b) instalar o **px** (px-proxy, https://github.com/genotrance/px) — um proxy local que faz a autenticação SSPI automaticamente com as credenciais do Windows logado (é exatamente o "igual ao Chrome"); nesse caso o usuário aponta `PROXY_URL=http://127.0.0.1:3128` para o px. Documentar a instalação do px no README (download do exe, `px --save`, configurar como serviço opcional).
- Não adicionar o px como dependência do projeto — é ferramenta externa opcional.

## Tarefas

1. `app/servicos/proxy_config.py`: implementa a cadeia de resolução acima; expõe `resolver_proxy(url_destino) -> dict | None` (mounts/proxies prontos para o httpx) e `diagnostico() -> dict` (modo, mecanismo usado, proxy efetivo com credenciais mascaradas, resultado do PAC se houver).
2. **TLS corporativo**: proxies corporativos frequentemente fazem inspeção TLS com CA própria. Adicionar `PROXY_CA_BUNDLE` (caminho de um .pem para verificação) e `TLS_VERIFY` (`true` default; `false` desliga verificação com WARNING destacado no log e na UI — apenas para diagnóstico). Aplicar no httpx client.
3. Integrar em `taxweb_auth.py` e `taxweb_client.py`: ambos criam o client httpx com o resultado de `resolver_proxy` + config TLS. Timeout de conexão via proxy: manter os atuais.
4. **UI (aba Configuração)**: seção "Rede/Proxy" mostrando o diagnóstico (modo, proxy efetivo, PAC, CA bundle, TLS verify) e um botão **"Testar conectividade"** que faz um GET leve na TaxWeb (ex.: `{TAXWEB_BASE_URL}/version`) reportando: DNS ok, proxy usado, HTTP status, tempo. Erros 407 devem aparecer com a mensagem orientativa (Basic ou px).
5. **Testes** (sem rede real, mockando): precedência da cadeia (env > auto > direto), `PROXY_MODE=off` ignora tudo, NO_PROXY respeitado para localhost, credenciais nunca aparecem em logs/diagnóstico (mascaradas como `usuario:***`), PAC com falha não derruba a resolução, TLS_VERIFY=false gera warning. Testar `getproxies()`/registro via mock (não depender de Windows no CI).
6. Atualizar `ESPECIFICACAO.md` (nova seção §3.1 Rede/Proxy com a tabela de variáveis e a cadeia de resolução), `.env.exemplo` (bloco comentado com os três cenários: sem proxy, proxy com Basic, px para NTLM), `README.md` (troubleshooting: 407, TLS/CA, como instalar px) e `STATUS.md`.

## Variáveis novas (resumo p/ .env.exemplo)

| Variável | Default | Uso |
|---|---|---|
| `PROXY_MODE` | `auto` | `auto` / `env` / `off` |
| `PROXY_URL` | — | Proxy explícito (`http://host:porta`) |
| `PROXY_USER` / `PROXY_PASS` | — | Autenticação Basic no proxy |
| `NO_PROXY` | `localhost,127.0.0.1` | Exceções |
| `PROXY_CA_BUNDLE` | — | CA .pem p/ inspeção TLS corporativa |
| `TLS_VERIFY` | `true` | `false` só para diagnóstico (warning) |

## Critérios de aceite

- Sem proxy na rede: tudo continua funcionando sem nenhuma variável nova (modo auto → direto).
- Com `PROXY_URL` apontando para um proxy de teste: token e calctaxes passam por ele (verificável no log do proxy).
- Máquina Windows com proxy do sistema configurado e `.env` sem proxy: a autodetecção encontra e usa o proxy (log mostra o mecanismo).
- Botão "Testar conectividade" reporta corretamente os cenários ok / 407 / TLS.
- Nenhuma credencial de proxy aparece em log ou na UI; `python -m pytest` verde; `STATUS.md` atualizado.
