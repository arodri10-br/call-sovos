import { basicSetup, EditorView } from 'https://esm.sh/codemirror@6.0.1';
import { EditorState } from 'https://esm.sh/@codemirror/state@6.5.2';
import { json } from 'https://esm.sh/@codemirror/lang-json@6.0.2';
import { oneDark } from 'https://esm.sh/@codemirror/theme-one-dark@6.1.2';

const example = await (await fetch('/api/payload-manual/exemplo')).json();
const view = new EditorView({
  state: EditorState.create({ doc: JSON.stringify(example, null, 2), extensions: [basicSetup, json(), oneDark] }),
  parent: document.querySelector('#manual-editor'),
});

window.getManualPayload = () => view.state.doc.toString();
