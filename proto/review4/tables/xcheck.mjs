// Second implementation of the R21 vectors (JavaScript, node:crypto), written from the rules in pkf8.py's
// docstrings, sharing only codec.mjs (the independent 0.4 codec from proto/kernel).
// Run: PK_VECTORS=vectors.json node xcheck.mjs   (env var, because codec.mjs treats argv[2] as its own input)
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { parse, contentHash, toJson } from "./codec.mjs";

const sha = (b) => createHash("sha256").update(b).digest();
const B32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
function base32(buf) {
  let bits = 0, val = 0, out = "";
  for (const byte of buf) { val = (val << 8) | byte; bits += 8; while (bits >= 5) { out += B32[(val >>> (bits - 5)) & 31]; bits -= 5; } }
  if (bits > 0) out += B32[(val << (5 - bits)) & 31];
  return out;
}
function canonPair(p) {
  const i = p.indexOf(":");
  if (i < 0) throw new Error("bad-external-id");
  const sys = p.slice(0, i), ext = p.slice(i + 1);
  if (!/^[A-Za-z0-9][A-Za-z0-9.+_-]{0,63}$/.test(sys) || !ext || ext.includes("\0") || Buffer.byteLength(ext, "utf8") > 1024)
    throw new Error("bad-external-id");
  return sys.replace(/[A-Z]/g, (c) => c.toLowerCase()) + ":" + ext;
}
function externalId(vault, claim) {
  const msg = Buffer.concat([Buffer.from("pkf-external-id/1"), Buffer.from([0]), Buffer.from(vault, "utf8"), Buffer.from([0]),
    Buffer.from(canonPair(claim), "utf8")]);
  return "pk_" + base32(sha(msg)).toLowerCase().slice(0, 20);
}
const V = JSON.parse(readFileSync(process.env.PK_VECTORS, "utf8"));
let bad = 0, n = 0;
for (const v of V.revision) {
  n++;
  const [h, b] = parse(v.file);
  const hash = contentHash(h, b);
  const rev = sha(Buffer.from(v.slug.normalize("NFC") + "\n" + hash, "utf8")).toString("hex");
  const row = toJson(h);
  if (hash !== v.hash || rev !== v.rev || row !== v.row_header) { bad++; console.log("MISMATCH revision", v.name, { hash, rev, row }); }
}
for (const v of V.ids) {
  n++;
  let got;
  try { got = externalId(v.vault, v.claim); } catch (e) { got = "error:" + e.message; }
  if (got !== v.id) { bad++; console.log("MISMATCH id", v.claim, got, v.id); }
}
console.log(JSON.stringify({ vectors: n, mismatches: bad }));
process.exit(bad ? 1 : 0);
