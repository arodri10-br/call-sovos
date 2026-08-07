const tabs = document.querySelectorAll('.tab');
tabs.forEach((tab) => tab.addEventListener('click', () => {
  tabs.forEach((item) => item.classList.toggle('active', item === tab));
  document.querySelectorAll('.panel').forEach((panel) => panel.classList.toggle('active', panel.id === tab.dataset.tab));
  if (tab.dataset.tab === 'configuracao') loadStatus();
}));

function renderStatus(data) {
  const variables = Object.entries(data.variaveis_configuradas || {}).map(([name, configured]) =>
    `<div class="status-item"><span>${name}</span><strong class="${configured ? 'ok' : 'no'}">${configured ? 'Configurada' : 'Ausente'}</strong></div>`).join('');
  const counts = Object.entries(data.contagem_registros || {}).map(([name, count]) =>
    `<div class="status-item"><span>${name}</span><strong>${count} registro(s)</strong></div>`).join('');
  const dictionary = data.dicionario ? `<p class="muted">Spec sincronizado em ${data.dicionario.sincronizado_em} · ${data.dicionario.total_atributos} atributos · hash <code>${data.dicionario.hash_spec}</code></p>` : '<p class="muted">Spec ainda não sincronizado.</p>';
  const auth = data.servicos?.autenticacao || {};
  const network = data.rede_proxy || {};
  const authText = auth.override_manual ? 'Override manual ativo' : auth.cache_valido ? `Cache válido até ${auth.expira_em}` : auth.configurado ? 'OAuth configurado; token será obtido no envio' : 'OAuth não configurado';
  document.querySelector('#config-status').innerHTML = `<p>Versão ${data.versao_app} · Banco: <span class="${data.banco_ok ? 'ok' : 'no'}">${data.banco_ok ? 'OK' : 'indisponível'}</span></p>${dictionary}<h3>Autenticação TaxWeb</h3><p class="${auth.configurado ? 'ok' : 'no'}">${authText}</p><h3>Variáveis</h3><div class="status-grid">${variables}</div><h3>Banco</h3><div class="status-grid">${counts || '<div class="status-item">Sem tabelas disponíveis</div>'}</div>`;
  document.querySelector('#config-status').insertAdjacentHTML('beforeend', `<h3>Rede/Proxy</h3><div class="status-grid"><div class="status-item"><span>Modo</span><strong>${network.modo || 'auto'}</strong></div><div class="status-item"><span>Mecanismo</span><strong>${network.mecanismo || 'direto'}</strong></div><div class="status-item"><span>Proxy efetivo</span><strong>${network.proxy_efetivo || 'Conexão direta'}</strong></div><div class="status-item"><span>PAC</span><strong>${network.pac ? 'Detectado' : 'Não usado'}</strong></div><div class="status-item"><span>TLS</span><strong class="${network.tls_verify === false ? 'no' : 'ok'}">${network.tls_verify === false ? 'Verificação desativada' : 'Verificação ativa'}${network.ca_bundle ? ' · CA corporativa' : ''}</strong></div></div>`);
  const enabled = Boolean(data.servicos?.taxweb);
  const services = data.servicos || {};
  document.querySelector('#service-status').innerHTML = `<span class="service-state ${services.oracle ? 'ok' : 'no'}">Oracle</span><span class="service-state ${services.taxweb ? 'ok' : 'no'}">TaxWeb</span><span class="service-state ${auth.cache_valido || auth.override_manual ? 'ok' : 'no'}">OAuth</span>`;
  document.querySelector('#send-selected').disabled = !enabled;
  document.querySelector('#send-manual').disabled = !enabled;
  if (!enabled) document.querySelector('#execution-warnings').innerHTML = '<div class="warning-box">Configure TAXREFORM_TOKEN e TAXWEB_BASE_URL para habilitar os envios.</div>';
}

async function loadStatus() {
  try { renderStatus(await (await fetch('/api/status')).json()); }
  catch (_) { document.querySelector('#config-status').innerHTML = '<p class="no">Não foi possível consultar o status.</p>'; }
}

function renderDictionary(items) {
  const root = {};
  items.forEach((item) => {
    let cursor = root;
    const parts = item.caminho.split('.');
    parts.forEach((part, index) => {
      cursor[part] ||= index === parts.length - 1 ? { leaf: item } : { children: {} };
      if (index < parts.length - 1) cursor = cursor[part].children;
    });
  });
  const render = (tree) => Object.entries(tree).map(([name, node]) => {
    if (node.leaf) { const item = node.leaf; return `<div class="dictionary-leaf" title="${item.descricao || 'Sem descrição'}">${name}<small>${item.tipo}${item.em_array ? ' · array' : ''}</small></div>`; }
    return `<details open><summary>${name}</summary>${render(node.children)}</details>`;
  }).join('');
  document.querySelector('#dictionary-tree').innerHTML = render(root) || '<p class="muted">Nenhum atributo encontrado.</p>';
}

async function loadDictionary() {
  const filter = document.querySelector('#dictionary-filter').value;
  const response = await fetch(`/api/dicionario?filtro=${encodeURIComponent(filter)}`);
  const data = await response.json();
  document.querySelector('#dictionary-total').textContent = `${data.total} atributos (schema Sovos)`;
  document.querySelector('#dictionary-meta').textContent = data.meta ? `${data.meta.sincronizado_em} · ${data.meta.hash_spec.slice(0, 12)}` : '';
  renderDictionary(data.atributos);
}

document.querySelector('#dictionary-filter').addEventListener('input', loadDictionary);
document.querySelector('#dictionary-sync').addEventListener('click', async () => {
  await fetch('/api/dicionario/sync', { method: 'POST' });
  await loadDictionary();
  await loadStatus();
});
document.querySelector('#refresh-token').addEventListener('click', async () => { const response = await fetch('/api/taxweb/token/renovar', { method: 'POST' }); const data = await response.json(); if (response.ok) { window.showToast?.('Token renovado.'); loadStatus(); } else window.showToast?.(`${data.erro}: ${data.detalhe}`); });
document.querySelector('#refresh-token').insertAdjacentHTML('afterend', '<button id="test-connectivity" class="action-button" type="button">Testar conectividade</button>');
document.querySelector('#test-connectivity').addEventListener('click', async () => { const response = await fetch('/api/rede/testar-conectividade', { method: 'POST' }); const data = await response.json(); window.showToast?.(data.ok ? `Conectividade OK · ${data.detalhe} · ${data.duracao_ms} ms` : data.detalhe); });

loadDictionary();
loadStatus();

window.showToast = (message) => { const toast = document.querySelector('#toast'); toast.textContent = message; toast.classList.add('show'); window.setTimeout(() => toast.classList.remove('show'), 2200); };

async function validateSql() {
  const response = await fetch('/api/sql/validar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ conteudo: window.getSqlContent() }) });
  renderValidation(await response.json());
}

function renderValidation(data) {
  const labels = { ok: 'OK', mapeado: 'Mapeado', desconhecido: 'Desconhecido' };
  document.querySelector('#validation-counts').innerHTML = Object.entries(data.contadores).map(([state, count]) => `<span class="state-${state === 'ok' ? 'ok' : state === 'mapeado' ? 'mapped' : 'unknown'}">${labels[state]}: ${count}</span>`).join('');
  document.querySelector('#validation-list').innerHTML = data.aliases.map((item) => `<div class="validation-row"><span class="state-${item.estado === 'ok' ? 'ok' : item.estado === 'mapeado' ? 'mapped' : 'unknown'}">${item.alias_sql}</span> <span class="muted">linha ${item.linha}</span>${item.sugestoes.map((suggestion) => `<button data-alias="${item.alias_sql}" data-suggestion="${suggestion}">aceitar ${suggestion}</button>`).join('')}</div>`).join('') || '<p class="muted">Nenhum alias encontrado.</p>';
  document.querySelectorAll('#validation-list button').forEach((button) => button.addEventListener('click', async () => { await fetch('/api/depara', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ alias_sql: button.dataset.alias, caminho_api: button.dataset.suggestion, origem: 'sugerido' }) }); await validateSql(); }));
}

document.querySelector('#validate-sql').addEventListener('click', validateSql);
document.querySelector('#save-sql').addEventListener('click', async () => {
  const name = window.prompt('Nome da versão SQL:');
  if (!name) return;
  await fetch('/api/sql/versoes', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nome: name, conteudo: window.getSqlContent() }) });
  window.location.reload();
});
document.querySelector('#load-version').addEventListener('click', async () => { const version = await (await fetch(`/api/sql/versoes/${document.querySelector('#version-select').value}`)).json(); window.setSqlContent(version.conteudo); });
document.querySelector('#compare-version').addEventListener('click', async () => { const versions = [...document.querySelector('#version-select').options].map((option) => option.value); if (versions.length < 2) return; const response = await (await fetch(`/api/sql/versoes/${versions[0]}/comparar/${versions[1]}`)).json(); const diff = Diff.createTwoFilesPatch(response.esquerda.nome, response.direita.nome, response.esquerda.conteudo, response.direita.conteudo); const box = document.querySelector('#sql-diff'); box.textContent = diff; box.classList.remove('hidden'); });

async function loadDepara() {
  const items = await (await fetch('/api/depara')).json();
  document.querySelector('#depara-table').innerHTML = `<table><thead><tr><th>Alias SQL</th><th>Caminho API</th><th>Origem</th><th>Status</th><th></th></tr></thead><tbody>${items.map((item) => `<tr><td>${item.alias_sql}</td><td>${item.caminho_api}</td><td>${item.origem}</td><td class="${item.caminho_ativo ? 'state-ok' : 'stale'}">${item.caminho_ativo ? 'Ativo' : 'Inexistente/inativo'}</td><td><button class="action-button" data-delete-mapping="${item.id}">Excluir</button></td></tr>`).join('')}</tbody></table>`;
  document.querySelectorAll('[data-delete-mapping]').forEach((button) => button.addEventListener('click', async () => { await fetch(`/api/depara/${button.dataset.deleteMapping}`, { method: 'DELETE' }); loadDepara(); }));
}
document.querySelector('#depara-form').addEventListener('submit', async (event) => { event.preventDefault(); const response = await fetch('/api/depara', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ alias_sql: document.querySelector('#mapping-alias').value, caminho_api: document.querySelector('#mapping-path').value }) }); if (response.ok) { event.target.reset(); loadDepara(); } });
document.querySelector('#export-depara').addEventListener('click', async () => { const blob = new Blob([JSON.stringify(await (await fetch('/api/depara/exportar')).json(), null, 2)], { type: 'application/json' }); const link = document.createElement('a'); link.href = URL.createObjectURL(blob); link.download = 'de-para.json'; link.click(); URL.revokeObjectURL(link.href); });
document.querySelector('#import-depara').addEventListener('change', async (event) => { const text = await event.target.files[0].text(); await fetch('/api/depara/importar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: text }); loadDepara(); });
loadDepara();

function renderOracleStatus(data) {
  const target = document.querySelector('#oracle-status');
  target.innerHTML = `<p class="${data.conectado ? 'ok' : 'no'}">${data.detalhe}</p>`;
}

async function loadExecutionVersions() {
  const versions = await (await fetch('/api/sql/versoes')).json();
  document.querySelector('#execution-version').innerHTML = versions.map((version) => `<option value="${version.id}">${version.nome}</option>`).join('');
}

async function oraclePing() {
  const response = await fetch('/api/oracle/ping');
  renderOracleStatus(await response.json());
}

function renderExecution(data) {
  document.querySelector('#execution-warnings').innerHTML = (data.avisos || []).map((warning) => `<div class="warning-box">${warning}</div>`).join('');
  window.lastExecutionPayloads = (data.payloads || []).map((item, index) => ({ ...item, dados_brutos: data.dados_brutos?.[index]?.linhas }));
  document.querySelector('#payload-previews').innerHTML = window.lastExecutionPayloads.map((item, index) => `<details class="payload-card" ${index === 0 ? 'open' : ''}><summary><label><input type="checkbox" data-payload-index="${index}" checked> Nota ${item.chave_nf || 'única'}</label></summary><pre>${JSON.stringify(item.payload, null, 2)}</pre></details>`).join('') || '<p class="muted">A query não retornou linhas.</p>';
  const rawRows = (data.dados_brutos || []).flatMap((group) => group.linhas || []);
  const columns = [...new Set(rawRows.flatMap((row) => Object.keys(row)))];
  document.querySelector('#raw-data-table').innerHTML = rawRows.length ? `<table><thead><tr>${columns.map((column) => `<th>${column}</th>`).join('')}</tr></thead><tbody>${rawRows.map((row) => `<tr>${columns.map((column) => `<td>${row[column] ?? ''}</td>`).join('')}</tr>`).join('')}</tbody></table>` : '<p class="muted">Sem dados brutos.</p>';
}

document.querySelector('#oracle-ping').addEventListener('click', oraclePing);
document.querySelector('#execute-sql').addEventListener('click', async () => {
  const response = await fetch('/api/oracle/executar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ sql_versao_id: Number(document.querySelector('#execution-version').value) }) });
  const data = await response.json();
  if (!response.ok) { document.querySelector('#execution-warnings').innerHTML = `<div class="warning-box">${data.erro}: ${data.detalhe}</div>`; return; }
  renderExecution(data);
});
document.querySelector('#send-selected').addEventListener('click', async () => {
  const selected = [...document.querySelectorAll('[data-payload-index]:checked')].map((input) => window.lastExecutionPayloads[Number(input.dataset.payloadIndex)]);
  const response = await fetch('/api/testes/enviar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ payloads: selected, origem: 'oracle', sql_versao_id: Number(document.querySelector('#execution-version').value) }) });
  const data = await response.json();
  document.querySelector('#send-results').innerHTML = response.ok ? data.testes.map((test) => `<span class="send-result ${test.classificacao}">Nota ${test.chave_nf || test.id}: ${test.classificacao} · <button class="history-link" type="button">ver no histórico</button></span>`).join('') : `<div class="warning-box">${data.erro}: ${data.detalhe}</div>`;
  document.querySelectorAll('.history-link').forEach((button) => button.addEventListener('click', () => document.querySelector('[data-tab="historico"]').click()));
});

function parseManualPayload() {
  try { return { payload: JSON.parse(window.getManualPayload()) }; }
  catch (_) { document.querySelector('#manual-warnings').innerHTML = '<div class="warning-box">JSON inválido. Corrija o conteúdo antes de validar ou enviar.</div>'; return null; }
}
document.querySelector('#validate-manual').addEventListener('click', async () => {
  const data = parseManualPayload(); if (!data) return;
  const result = await (await fetch('/api/payload-manual/validar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })).json();
  document.querySelector('#manual-warnings').innerHTML = result.avisos.length ? result.avisos.map((warning) => `<div class="warning-box">${warning.caminho}: esperado ${warning.esperado}, recebido ${warning.recebido}</div>`).join('') : '<p class="ok">Tipos compatíveis com o dicionário.</p>';
});
document.querySelector('#copy-manual').addEventListener('click', async () => { await navigator.clipboard.writeText(window.getManualPayload()); document.querySelector('#manual-warnings').innerHTML = '<p class="ok">Payload copiado.</p>'; });
document.querySelector('#download-manual').addEventListener('click', () => { const link = document.createElement('a'); link.href = URL.createObjectURL(new Blob([window.getManualPayload()], { type: 'application/json' })); link.download = 'payload-manual.json'; link.click(); URL.revokeObjectURL(link.href); });
document.querySelector('#send-manual').addEventListener('click', async () => {
  const data = parseManualPayload(); if (!data) return;
  const response = await fetch('/api/testes/enviar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ payloads: [data], origem: 'manual' }) });
  const result = await response.json();
  document.querySelector('#manual-results').innerHTML = response.ok ? result.testes.map((test) => `<span class="send-result ${test.classificacao}">Envio ${test.id}: ${test.classificacao}</span>`).join('') : `<div class="warning-box">${result.erro}: ${result.detalhe}</div>`;
});
loadExecutionVersions();
oraclePing();
