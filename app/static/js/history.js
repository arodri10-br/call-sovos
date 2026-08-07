let historyGrid;
let currentTest;

const escapeHtml = (value) => String(value ?? '').replace(/[&<>'"]/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#039;', '"': '&quot;' })[char]);

function badge(cell) {
  const value = cell.getValue();
  return `<span class="history-badge ${value}">${escapeHtml(value)}</span>`;
}

function flattenResponse(value, keys, result = {}) {
  if (Array.isArray(value)) { value.forEach((item) => flattenResponse(item, keys, result)); return result; }
  if (!value || typeof value !== 'object') return result;
  Object.entries(value).forEach(([key, child]) => { if (keys.includes(key) && result[key] === undefined) result[key] = child; flattenResponse(child, keys, result); });
  return result;
}

function jsonTree(value) {
  if (value === null || typeof value !== 'object') return `<span class="json-value">${escapeHtml(JSON.stringify(value))}</span>`;
  const entries = Array.isArray(value) ? value.map((item, index) => [index, item]) : Object.entries(value);
  return `<details open class="json-tree"><summary>${Array.isArray(value) ? `[${entries.length}]` : `{${entries.length}}`}</summary>${entries.map(([key, child]) => `<div><strong>${escapeHtml(key)}</strong>: ${jsonTree(child)}</div>`).join('')}</details>`;
}

async function copyContent(value) {
  await navigator.clipboard.writeText(JSON.stringify(value, null, 2));
}

function downloadJson(value, filename) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }));
  link.download = filename;
  link.click();
  URL.revokeObjectURL(link.href);
}

function renderModal(tab = 'summary') {
  const content = document.querySelector('#history-modal-content');
  document.querySelectorAll('.modal-tab').forEach((button) => button.classList.toggle('active', button.dataset.historyTab === tab));
  if (tab === 'summary') {
    const responseValues = flattenResponse(currentTest.response, ['vlICMS', 'vlBaseICMS', 'vlICMSST', 'vlIPI', 'vlPIS', 'vlCOFINS', 'mensagens', 'calcSituacao']);
    content.innerHTML = `<div class="modal-actions"><button data-copy="summary" class="action-button">Copiar</button></div><dl class="summary-grid"><dt>Chave NF</dt><dd>${escapeHtml(currentTest.chave_nf || '-')}</dd><dt>Endpoint</dt><dd>${escapeHtml(currentTest.endpoint)}</dd><dt>Origem</dt><dd>${escapeHtml(currentTest.origem)}</dd><dt>Versão SQL</dt><dd>${currentTest.sql_versao_id ? `<button class="sql-link" data-version="${currentTest.sql_versao_id}">${escapeHtml(currentTest.sql_versao_nome || currentTest.sql_versao_id)}</button>` : '-'}</dd><dt>Duração</dt><dd>${escapeHtml(currentTest.duracao_ms ?? '-')} ms</dd><dt>Classificação</dt><dd><button class="classify-button" data-classification="sucesso">Sucesso</button><button class="classify-button" data-classification="erro">Erro</button> <span class="history-badge ${currentTest.classificacao}">${escapeHtml(currentTest.classificacao)}</span> ${currentTest.classificacao_origem === 'manual' ? '<span class="manual-badge">manual</span>' : ''}</dd></dl><label class="observation-label">Observação<textarea id="test-observation">${escapeHtml(currentTest.observacao || '')}</textarea></label><button id="save-observation" class="action-button">Salvar observação</button><h3>Valores calculados</h3>${jsonTree(responseValues)}`;
  } else if (tab === 'request' || tab === 'response') {
    const value = currentTest[tab === 'request' ? 'payload' : 'response'];
    const fileType = tab === 'request' ? 'payload' : 'response';
    content.innerHTML = `<div class="modal-actions"><button data-copy="${tab}" class="action-button">Copiar</button><a class="action-button" href="/api/testes/${currentTest.id}/arquivo/${fileType}">Download</a></div>${jsonTree(value)}`;
  } else {
    const rows = Array.isArray(currentTest.dados_brutos) ? currentTest.dados_brutos : [];
    const columns = [...new Set(rows.flatMap((row) => Object.keys(row)))];
    content.innerHTML = `<div class="modal-actions"><button data-copy="raw" class="action-button">Copiar</button><button id="download-raw" class="action-button">Download</button></div>${rows.length ? `<div class="raw-scroll"><table><thead><tr>${columns.map((column) => `<th>${escapeHtml(column)}</th>`).join('')}</tr></thead><tbody>${rows.map((row) => `<tr>${columns.map((column) => `<td>${escapeHtml(row[column])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>` : '<p class="muted">Dados brutos não disponíveis para este teste.</p>'}`;
  }
  content.querySelectorAll('[data-copy]').forEach((button) => button.addEventListener('click', () => copyContent(button.dataset.copy === 'summary' ? currentTest.resumo : button.dataset.copy === 'request' ? currentTest.payload : button.dataset.copy === 'response' ? currentTest.response : currentTest.dados_brutos)));
  content.querySelectorAll('.classify-button').forEach((button) => button.addEventListener('click', async () => { currentTest = await (await fetch(`/api/testes/${currentTest.id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ classificacao: button.dataset.classification }) })).json(); renderModal('summary'); loadHistory(); }));
  content.querySelector('#save-observation')?.addEventListener('click', async () => { currentTest = await (await fetch(`/api/testes/${currentTest.id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ observacao: document.querySelector('#test-observation').value }) })).json(); renderModal('summary'); loadHistory(); });
  content.querySelector('#download-raw')?.addEventListener('click', () => downloadJson(currentTest.dados_brutos, `raw_${currentTest.id}.json`));
  content.querySelector('.sql-link')?.addEventListener('click', (event) => { document.querySelector('[data-tab="sql"]').click(); document.querySelector('#version-select').value = event.target.dataset.version; document.querySelector('#load-version').click(); document.querySelector('#history-modal').close(); });
}

async function openTest(testId) {
  currentTest = await (await fetch(`/api/testes/${testId}`)).json();
  document.querySelector('#history-modal-title').textContent = `Teste #${currentTest.id}`;
  renderModal();
  document.querySelector('#history-modal').showModal();
}

async function loadHistory() {
  const data = await (await fetch('/api/testes')).json();
  if (!historyGrid) {
    historyGrid = new Tabulator('#history-grid', { data, layout: 'fitColumns', selectableRows: true, pagination: true, paginationMode: 'local', paginationSize: 15, columns: [
      { title: 'ID', field: 'id', width: 65 }, { title: 'Data/hora', field: 'criado_em', minWidth: 170 }, { title: 'Origem', field: 'origem', width: 100 }, { title: 'Chave NF', field: 'chave_nf', minWidth: 150 }, { title: 'Natureza', field: 'resumo.natureza', minWidth: 130 }, { title: 'UF emit→dest', formatter: (cell) => `${cell.getRow().getData().resumo.uf_emit || '-'} → ${cell.getRow().getData().resumo.uf_dest || '-'}`, minWidth: 120 }, { title: 'Itens', field: 'resumo.itens', width: 70 }, { title: 'Vl total', field: 'resumo.vl_total', minWidth: 100 }, { title: 'HTTP', field: 'http_status', width: 75 }, { title: 'Duração', field: 'duracao_ms', width: 90 }, { title: 'Classificação', field: 'classificacao', formatter: badge, width: 125 }, { title: 'Observação', field: 'observacao', minWidth: 160 },
    ] });
    historyGrid.on('rowClick', (_, row) => openTest(row.getData().id));
  } else historyGrid.replaceData(data);
}

document.querySelector('#history-filter').addEventListener('change', (event) => { if (event.target.value) historyGrid.setFilter('classificacao', '=', event.target.value); else historyGrid.clearFilter(); });
document.querySelector('#download-selected').addEventListener('click', async () => { const ids = historyGrid.getSelectedData().map((item) => item.id); if (!ids.length) return; const response = await fetch('/api/testes/zip', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ids }) }); const blob = await response.blob(); const link = document.createElement('a'); link.href = URL.createObjectURL(blob); link.download = 'callSovos_testes.zip'; link.click(); URL.revokeObjectURL(link.href); });
document.querySelector('#close-history-modal').addEventListener('click', () => document.querySelector('#history-modal').close());
document.querySelectorAll('.modal-tab').forEach((button) => button.addEventListener('click', () => renderModal(button.dataset.historyTab)));
document.querySelector('[data-tab="historico"]').addEventListener('click', loadHistory);
loadHistory();
