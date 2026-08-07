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
  document.querySelector('#config-status').innerHTML = `<p>Versão ${data.versao_app} · Banco: <span class="${data.banco_ok ? 'ok' : 'no'}">${data.banco_ok ? 'OK' : 'indisponível'}</span></p>${dictionary}<h3>Variáveis</h3><div class="status-grid">${variables}</div><h3>Banco</h3><div class="status-grid">${counts || '<div class="status-item">Sem tabelas disponíveis</div>'}</div>`;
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
  document.querySelector('#dictionary-total').textContent = `${data.total} atributo(s)`;
  renderDictionary(data.atributos);
}

document.querySelector('#dictionary-filter').addEventListener('input', loadDictionary);
document.querySelector('#dictionary-sync').addEventListener('click', async () => {
  await fetch('/api/dicionario/sync', { method: 'POST' });
  await loadDictionary();
  await loadStatus();
});

loadDictionary();
loadStatus();
