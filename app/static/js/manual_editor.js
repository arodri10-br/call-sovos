// As extensões usam as mesmas versões de state/view para evitar estados
// incompatíveis do CodeMirror durante seleção e edição.
import { basicSetup } from 'https://esm.sh/codemirror@6.0.2?deps=@codemirror/state@6.7.1,@codemirror/view@6.43.8';
import { EditorView } from 'https://esm.sh/@codemirror/view@6.43.8?deps=@codemirror/state@6.7.1';
import { EditorState } from 'https://esm.sh/@codemirror/state@6.7.1';
import { json } from 'https://esm.sh/@codemirror/lang-json@6.0.2?deps=@codemirror/state@6.7.1,@codemirror/view@6.43.8';
import { oneDark } from 'https://esm.sh/@codemirror/theme-one-dark@6.1.2?deps=@codemirror/state@6.7.1,@codemirror/view@6.43.8';

const example = await (await fetch('/api/payload-manual/exemplo')).json();
const view = new EditorView({
  state: EditorState.create({ doc: JSON.stringify(example, null, 2), extensions: [basicSetup, json(), oneDark] }),
  parent: document.querySelector('#manual-editor'),
});

window.getManualPayload = () => view.state.doc.toString();
