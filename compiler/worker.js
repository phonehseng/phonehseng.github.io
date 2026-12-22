// runs pycc, the C compiler, inside the visitor's browser and away from the page, so a stuck program cannot freeze it
// pyodide is python built for browsers. it is fetched only once someone presses run
'use strict';

const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/';
importScripts(PYODIDE + 'pyodide.js');

const ready = (async () => {
  const [py, zip] = await Promise.all([
    loadPyodide({ indexURL: PYODIDE }),
    fetch('pycc.zip?v=971c7b2e').then(r => { if (!r.ok) throw new Error('the compiler did not load'); return r.arrayBuffer(); }),
  ]);
  py.unpackArchive(zip, 'zip', { extractDir: '/pycc' });
  py.runPython(`
import contextlib, io, os, sys
sys.path.insert(0, '/pycc')
from pycc.cli import main

def run(name, code):
    os.makedirs('/work', exist_ok=True)
    os.chdir('/work')
    for old in os.listdir('.'):
        os.remove(old)
    with open(name, 'w', encoding='utf-8') as f:
        f.write(code)
    out = io.StringIO()
    sys.stdin = io.StringIO('')
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            status = main(['run', name])
        except SystemExit as stop:
            status = stop.code
    return out.getvalue(), status if isinstance(status, int) else 1
`);
  return py.globals.get('run');
})();

ready.then(() => postMessage({ ready: true }), e => postMessage({ failed: String(e) }));

onmessage = async ({ data }) => {
  try {
    const result = (await ready)(data.name, data.code);
    const [text, status] = result.toJs();
    result.destroy();
    postMessage({ text, status });
  } catch (e) {
    postMessage({ failed: String(e) });
  }
};
