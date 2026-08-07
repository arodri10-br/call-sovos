// As extensões usam as mesmas versões de state/view para evitar estados
// incompatíveis do CodeMirror durante seleção e edição.
import { basicSetup } from 'https://esm.sh/codemirror@6.0.2?deps=@codemirror/state@6.7.1,@codemirror/view@6.43.8';
import { EditorView } from 'https://esm.sh/@codemirror/view@6.43.8?deps=@codemirror/state@6.7.1';
import { EditorState } from 'https://esm.sh/@codemirror/state@6.7.1';
import { sql } from 'https://esm.sh/@codemirror/lang-sql@6.10.0?deps=@codemirror/state@6.7.1,@codemirror/view@6.43.8';
import { oneDark } from 'https://esm.sh/@codemirror/theme-one-dark@6.1.2?deps=@codemirror/state@6.7.1,@codemirror/view@6.43.8';

let view;
const initial = 'SELECT\n  "docfiscal.emitente.cnpj"\nFROM dual';

function createEditor(content) {
  view = new EditorView({
    state: EditorState.create({ doc: content || initial, extensions: [basicSetup, sql(), oneDark] }),
    parent: document.querySelector('#sql-editor'),
  });
}

window.getSqlContent = () => view ? view.state.doc.toString() : initial;
window.setSqlContent = (content) => {
  if (!view) return;
  view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: content } });
};

createEditor(initial);
const versions = await (await fetch('/api/sql/versoes')).json();
const select = document.querySelector('#version-select');
select.innerHTML = versions.map((version) => `<option value="${version.id}">${version.nome} · ${version.criado_em}</option>`).join('');
if (versions[0]) window.setSqlContent((await (await fetch(`/api/sql/versoes/${versions[0].id}`)).json()).conteudo);
