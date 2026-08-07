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
  document.querySelector('#config-status').innerHTML = `<p>Versão ${data.versao_app} · Banco: <span class="${data.banco_ok ? 'ok' : 'no'}">${data.banco_ok ? 'OK' : 'indisponível'}</span></p><h3>Variáveis</h3><div class="status-grid">${variables}</div><h3>Banco</h3><div class="status-grid">${counts || '<div class="status-item">Sem tabelas disponíveis</div>'}</div>`;
}

async function loadStatus() {
  try { renderStatus(await (await fetch('/api/status')).json()); }
  catch (_) { document.querySelector('#config-status').innerHTML = '<p class="no">Não foi possível consultar o status.</p>'; }
}

loadStatus();
