// A side check, not part of the Rust work: the independent JavaScript codec (proto/kernel/codec.mjs)
// against the Python reference on the same differential corpus.
//   CASES=cases.jsonl node js_vs_py.mjs [max]
import fs from "node:fs";
import { parse, canonical, contentHash, toJson } from "../../kernel/codec.mjs";
const max = Number(process.argv[2] || 1e9);
const dec = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
let n = 0, skipped = 0, bad = 0; const kinds = {}; const examples = []; const feat = {};
const FEATURES = [["control 0x1c-0x1f", /[\x1c-\x1f]/], ["unicode whitespace (nbsp, U+3000, U+1680, U+2028...)", /[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\u0085]/],
  ["non-ASCII digits", /[\u0660-\u0669\u0966-\u096f]/], ["re.I fold chars (dotless i, long s, Kelvin)", /[\u0131\u0130\u017f\u212a]/], ["lone CR in body/header", /\r(?!\n)/], ["BOM inside", /\ufeff/]];
for (const line of fs.readFileSync(process.env.CASES, "utf8").split("\n")) {
  if (!line || n >= max) continue;
  const c = JSON.parse(line);
  if (c.kind !== "doc") continue;
  let text;
  try { text = dec.decode(Buffer.from(c.in, "hex")); } catch { skipped++; continue; }
  n++;
  let got;
  try { const [h, b] = parse(text); const can = canonical(h, b); got = { ok: true, can, hash: contentHash(h, b), row: toJson(h) }; }
  catch (e) { got = { ok: false, err: e.constructor.name }; }
  const py = c.py;
  let same;
  if (py.ok) same = got.ok && Buffer.from(got.can).toString("hex") === py.canonical && got.hash === py.hash && got.row === py.row;
  else same = !got.ok;
  if (!same) {
    bad++;
    const why = py.ok ? (got.ok ? "canonical/hash differ" : `js rejects (${got.err}), python accepts`) : "js accepts, python rejects";
    kinds[why] = (kinds[why] || 0) + 1;
    let hit = false;
    for (const [name, re] of FEATURES) if (re.test(text)) { feat[name] = (feat[name] || 0) + 1; hit = true; }
    if (!hit) { feat["none of the above"] = (feat["none of the above"] || 0) + 1; if (feat["none of the above"] <= 4) examples.push({ why, input: text.slice(0, 200), py: py.ok ? "(accepted)" : py.err }); }
  }
}
console.log(JSON.stringify({ documents_compared: n, skipped_invalid_utf8: skipped, disagreements: bad, by_kind: kinds, disagreeing_inputs_containing: feat }, null, 1));
for (const e of examples) console.log(JSON.stringify(e));
