// Runs proto/kernel/vectors/codec.json (and optionally the differential corpus) through the wasm codec.
//   node run_vectors.mjs pkf_wasm.wasm codec.json [cases.jsonl]
import fs from "node:fs";
const [wasmPath, vecPath, casesPath, corpusDir] = process.argv.slice(2);
const { instance } = await WebAssembly.instantiate(fs.readFileSync(wasmPath), {});
const x = instance.exports;
const enc = new TextEncoder(), dec = new TextDecoder();

function put(bytes) {
  const p = x.pk_alloc(bytes.length);
  new Uint8Array(x.memory.buffer, p, bytes.length).set(bytes);
  return p;
}
function process_(bytes, slug = "") {
  const sb = enc.encode(slug);
  const p = put(bytes), sp = put(sb);
  const r = x.pk_process(p, bytes.length, sp, sb.length);
  const rp = Number(r >> 32n), rl = Number(r & 0xffffffffn);
  const out = new Uint8Array(x.memory.buffer, rp, rl).slice();
  x.pk_free(rp, rl); x.pk_free(p, bytes.length); x.pk_free(sp, sb.length);
  if (out[0] === 69) return { ok: false, err: dec.decode(out.subarray(1)) };
  const dv = new DataView(out.buffer, out.byteOffset);
  const cl = dv.getUint32(1, true), rwl = dv.getUint32(5, true);
  let o = 9;
  const canonical = dec.decode(out.subarray(o, o + cl)); o += cl;
  const row = dec.decode(out.subarray(o, o + rwl)); o += rwl;
  const hash = dec.decode(out.subarray(o, o + 64)); o += 64;
  const rev = dec.decode(out.subarray(o, o + 64));
  return { ok: true, canonical, hash, rev, row };
}

let bad = 0, n = 0, errs = 0;
for (const c of JSON.parse(fs.readFileSync(vecPath, "utf8"))) {
  n++;
  const r = process_(enc.encode(c.input));
  if (c.error) { errs++; if (r.ok) { bad++; console.log("SHOULD REJECT:", c.name); } continue; }
  if (!r.ok || r.canonical !== c.canonical || r.hash !== c.hash || r.row !== c.row_header) {
    bad++; console.log("MISMATCH:", c.name, r.ok ? "" : r.err);
  }
}
console.log(`wasm vectors: ${n} (${errs} must-reject), mismatches: ${bad}`);
let diffBad = 0;
if (casesPath) {
  let total = 0; const t0 = performance.now(); let bytes = 0;
  for (const line of fs.readFileSync(casesPath, "utf8").split("\n")) {
    if (!line) continue;
    const c = JSON.parse(line);
    if (c.kind !== "doc") continue;
    const data = Buffer.from(c.in, "hex"); bytes += data.length; total++;
    const r = process_(new Uint8Array(data), c.slug);
    const py = c.py;
    const same = py.ok ? r.ok && Buffer.from(r.canonical).toString("hex") === py.canonical && r.hash === py.hash && r.rev === py.rev && r.row === py.row
                       : !r.ok && r.err === py.err;
    if (!same) { diffBad++; if (diffBad < 5) console.log("DIFF:", JSON.stringify(c).slice(0, 300), JSON.stringify(r).slice(0, 200)); }
  }
  const s = (performance.now() - t0) / 1000;
  console.log(`wasm differential: ${total} documents vs Python, disagreements: ${diffBad}; ${(bytes / 1e6 / s).toFixed(1)} MB/s incl. node<->wasm copies`);
}
if (corpusDir) {
  const files = [];
  const walk = (d) => { for (const e of fs.readdirSync(d, { withFileTypes: true })) { if (e.name.startsWith(".")) continue; const p = d + "/" + e.name; e.isDirectory() ? walk(p) : e.name.endsWith(".md") && files.push(new Uint8Array(fs.readFileSync(p))); } };
  walk(corpusDir);
  const mb = files.reduce((a, f) => a + f.length, 0) / 1e6;
  let best = 1e9;
  for (let rep = 0; rep < 3; rep++) { const t = performance.now(); for (const f of files) process_(f, "x"); best = Math.min(best, (performance.now() - t) / 1000); }
  console.log(`wasm codec on ${files.length} files (${mb.toFixed(1)} MB): ${(mb / best).toFixed(0)} MB/s (parse+canonical+sha256+row json, 1 thread, incl. copies in/out)`);
}
process.exit(bad || diffBad ? 1 : 0);
