"""Bundle the local wa-sqlite FTS5 build (livestore fork, SQLite 3.50.4) into one classic script.

No network: the sources are the copy already on this Mac. The ES-module syntax is rewritten so the
script can be evaluated with `new Function` inside Obsidian (no dynamic import of any module):
  dist/fts5/wa-sqlite.mjs   -> window.__pkWaModule  (Emscripten factory; wasm passed as wasmBinary)
  src/sqlite-constants.js   -> window.__pkWaConst
  src/sqlite-api.js         -> window.__pkWaFactory

    python3 -B build_wasqlite.py /tmp/pk-real-iphone-wa.js
"""
import re
import sys

D = "/Users/tamas/.cache/trilith-re/livestorejs__livestore/packages/@livestore/wa-sqlite"

mjs = open(D + "/dist/fts5/wa-sqlite.mjs", encoding="utf-8").read()
assert mjs.count("import.meta.url") == 2 and mjs.rstrip().endswith("export default Module;")
mjs = mjs.replace("import.meta.url", '"capacitor://localhost/pk-real/wa-sqlite.mjs"')
mjs = mjs.rstrip()[: -len("export default Module;")] + "window.__pkWaModule = Module;\n"

const = open(D + "/src/sqlite-constants.js", encoding="utf-8").read()
names = re.findall(r"^export const (\w+)", const, re.M)
const = re.sub(r"^export const ", "const ", const, flags=re.M)
const = "(() => {\n" + const + "\nwindow.__pkWaConst = {" + ",".join(names) + "};\n})();\n"

api = open(D + "/src/sqlite-api.js", encoding="utf-8").read()
api = api.replace("import * as SQLite from './sqlite-constants.js'", "const SQLite = window.__pkWaConst")
api = api.replace("export * from './sqlite-constants.js'", "")
api = re.sub(r"^export (class|function) ", r"\1 ", api, flags=re.M)
assert not re.search(r"^\s*(import|export)\b", api, re.M), "unexpected module syntax left"
api = "(() => {\n" + api + "\nwindow.__pkWaFactory = Factory;\n})();\n"

out = "// bundled by build_wasqlite.py from " + D + "\n" + mjs + "\n" + const + "\n" + api
open(sys.argv[1], "w", encoding="utf-8").write(out)
print(sys.argv[1], len(out), "chars")
