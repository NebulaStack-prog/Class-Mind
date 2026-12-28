// The browser runs the same CPython model as lab.py. Nothing is sent to a compute server.
const indexURL = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
self.onmessage = async ({ data: { modules, params } }) => {
  try {
    importScripts(indexURL + "pyodide.js");
    const python = await loadPyodide({ indexURL });
    for (const [file, source] of Object.entries(modules)) python.FS.writeFile(file, source);
    python.globals.set("params_json", JSON.stringify(params));
    python.globals.set("emit", (message) => self.postMessage(JSON.parse(message)));
    python.runPython(`
import json
from research import paired

args = json.loads(params_json)
for seed in range(args["seed"], args["seed"] + args["count"]):
    def progress(step):
        emit(json.dumps({"seed": seed, "step": step}))
    progress(0)
    result = paired(seed, args["train"], args["test"], args["cost"], progress)
    emit(json.dumps({"row": {"seed": seed, **result}}))
`);
    self.postMessage({ done: true });
  } catch (error) {
    self.postMessage({ error: String(error) });
  }
};
