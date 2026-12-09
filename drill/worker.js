// 一問一答の Web Worker。Pyodide（追加パッケージなし）で py/drill/ の問題クラスを動かす。
// module worker として読み込むこと（beam/worker.js の注意と同じ）。版は import と PYODIDE_INDEX_URL の2か所。

import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.2/full/pyodide.mjs";

const PYODIDE_INDEX_URL = "https://cdn.jsdelivr.net/pyodide/v314.0.2/full/";
const DRILL_FILES = ["__init__.py", "_rounding.py", "core.py", "svgfig.py", "skills.py", "bank.py", "session.py", "estimate.py"];

async function fetchText(rel) {
  const resp = await fetch(new URL(rel, self.location.href), { cache: "no-cache" });
  if (!resp.ok) throw new Error(`fetch failed: ${rel} (${resp.status})`);
  return resp.text();
}

async function init() {
  const py = await loadPyodide({ indexURL: PYODIDE_INDEX_URL });
  py.FS.mkdirTree("/home/pyodide/drill");
  for (const f of DRILL_FILES) {
    py.FS.writeFile(`/home/pyodide/drill/${f}`, await fetchText(`../py/drill/${f}`));
  }
  py.runPython(`
import sys
if "/home/pyodide" not in sys.path:
    sys.path.insert(0, "/home/pyodide")
`);
  py.runPython(await fetchText("bridge.py"));
  self.postMessage({ type: "ready", skills: JSON.parse(py.runPython("skill_list()")) });
  return py;
}

const COMMANDS = ["set_state", "start", "answer", "finish_session", "readiness", "readiness_weeks"];
const ready = init();
ready.catch((err) => self.postMessage({ type: "init_error", message: String(err && err.message || err) }));

self.onmessage = async (event) => {
  const { id, cmd, arg } = event.data;
  try {
    const py = await ready;
    py.globals.set("_arg", JSON.stringify(arg));
    if (!COMMANDS.includes(cmd)) throw new Error("unknown command: " + cmd);
    const out = py.runPython(`${cmd}(_arg)`);
    self.postMessage({ type: "result", id, ...JSON.parse(out) });
  } catch (err) {
    self.postMessage({ type: "result", id, ok: false, message: String(err && err.message || err) });
  }
};
