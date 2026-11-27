// PKF 0.4 core codec, second implementation (JavaScript), written from the spec rules.
// Run: node codec.mjs vectors/codec.json   -> checks every vector, exits 1 on any mismatch.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

const FIRST = ["type", "id", "title", "kind", "status"];
const KEY = /^[A-Za-z_][A-Za-z0-9_-]*$/;
const NUMBER = /^-?(0|[1-9][0-9]*)(\.[0-9]+)?$/;
const DATE = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/;
const DATETIME = /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2}(\.[0-9]+)?)?(Z|[+-][0-9]{2}:[0-9]{2})?$/;
const YAMLISH = /^([-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?|0x[0-9a-fA-F]+|0o[0-7]+|[-+]?\.(inf|Inf|INF)|\.(nan|NaN|NAN)|(true|false|yes|no|on|off|y|n|null)|~)$/i;
const SPECIAL = new Set(":#[]{},&*!|>'\"%@`");
// PKF 0.4 §6.1 characters: whitespace is space and tab only; digits 0-9; ASCII case; no raw control characters.
const CONTROL = /[\x00-\x08\x0a-\x1f\x7f]/;
const trim = (s) => s.replace(/^[ \t]+|[ \t]+$/g, "");
const trimStart = (s) => s.replace(/^[ \t]+/, "");
const trimEnd = (s) => s.replace(/[ \t]+$/, "");
const hasLoneSurrogate = (v) => [...v].some((c) => { const cp = c.codePointAt(0); return cp >= 0xd800 && cp <= 0xdfff; });

class CodecError extends Error {}
class Num { constructor(t) { this.t = canonNumber(t); } }

function canonNumber(text) {
  if (!NUMBER.test(text)) throw new CodecError(`not a PKF number: ${text}`);
  const neg = text.startsWith("-");
  const t = neg ? text.slice(1) : text;
  let [whole, frac = ""] = t.split(".");
  frac = frac.replace(/0+$/, "");
  const out = whole + (frac ? "." + frac : "");
  return out === "0" ? "0" : (neg ? "-" + out : out);
}

function jsonStringEnd(s) { // index after the closing quote of a JSON string starting at 0
  for (let i = 1; i < s.length; i++) {
    if (s[i] === "\\") { i++; continue; }
    if (s[i] === '"') return i + 1;
  }
  throw new CodecError("unterminated string");
}

function scalar(raw) {
  let s = trim(raw);
  if (s.startsWith('"')) {
    const end = jsonStringEnd(s);
    let v;
    try { v = JSON.parse(s.slice(0, end)); } catch { throw new CodecError(`bad double-quoted string: ${s}`); }
    const rest = trim(s.slice(end));
    if (rest && !rest.startsWith("#")) throw new CodecError("text after string");
    if (hasLoneSurrogate(v)) throw new CodecError("lone surrogate in string");
    return v;
  }
  if (s.startsWith("'")) {
    const m = s.match(/^'((?:[^']|'')*)'[ \t]*(#[\s\S]*)?$/);
    if (!m) throw new CodecError("bad single-quoted string");
    return m[1].replaceAll("''", "'");
  }
  if (s.includes(" #")) s = trimEnd(s.split(" #")[0]);
  if (s.startsWith("[[") && s.endsWith("]]") && !s.includes(",")) return s;
  if (["", "~", "null", "Null", "NULL"].includes(s)) return null;
  if (["true", "True", "TRUE"].includes(s)) return true;
  if (["false", "False", "FALSE"].includes(s)) return false;
  if (NUMBER.test(s)) return new Num(s);
  if ("[{&*!|>%@`".includes(s[0]) || s.startsWith("- ") || s.startsWith("? ") || s.includes(": "))
    throw new CodecError(`not a flat scalar: ${s}`);
  return s;
}

function flowItems(inner) {
  const items = []; let cur = "", q = null;
  for (let i = 0; i < inner.length; i++) {
    const ch = inner[i];
    if (q === '"') {
      cur += ch;
      if (ch === "\\") { if (i + 1 >= inner.length) throw new CodecError("unterminated string in a list"); cur += inner[++i]; }
      else if (ch === '"') q = null;
    }
    else if (q === "'") { cur += ch; if (ch === "'") q = null; }
    else if (ch === '"' || ch === "'") { q = ch; cur += ch; }
    else if (ch === ",") { items.push(cur); cur = ""; }
    else if ("[]{}".includes(ch)) throw new CodecError("nested structure in a list");
    else cur += ch;
  }
  if (q) throw new CodecError("unterminated string in a list");
  if (trim(cur) || items.length) items.push(cur);
  return items.map((it) => {
    if (!trim(it)) throw new CodecError("empty list item");
    const v = scalar(it);
    if (v === null) throw new CodecError("null list item");
    return v;
  });
}

export function parse(text) {
  text = text.replace(/^﻿/, "").replaceAll("\r\n", "\n");
  if (!text.startsWith("---\n")) throw new CodecError("no header");
  const lines = text.split("\n");
  const end = lines.indexOf("---", 1);
  if (end < 0) throw new CodecError("header not closed");
  const header = new Map(); const explicitEmpty = new Set(); let key = null;
  for (const ln of lines.slice(1, end)) {
    if (CONTROL.test(ln)) throw new CodecError("control character in a header line");
    if (!trim(ln) || trimStart(ln).startsWith("#")) continue;
    if (ln.startsWith(" ") || ln.startsWith("\t")) {
      const m = ln.match(/^[ \t]+- ([\s\S]*)$/);
      if (!m || key === null || !Array.isArray(header.get(key))) throw new CodecError("nested or stray line");
      const v = scalar(m[1]);
      if (v === null) throw new CodecError("null list item");
      header.get(key).push(v);
      continue;
    }
    const i = ln.indexOf(":");
    const k = i < 0 ? "" : ln.slice(0, i);
    if (i < 0 || !KEY.test(k)) throw new CodecError("bad key line");
    if (header.has(k)) throw new CodecError(`duplicate key: ${k}`);
    const rest = trim(ln.slice(i + 1));
    const bareLink = rest.startsWith("[[") && rest.endsWith("]]") && !rest.includes(",");
    if (rest.startsWith("[") && !bareLink) {
      if (!rest.endsWith("]")) throw new CodecError("unclosed list");
      header.set(k, flowItems(rest.slice(1, -1)));
      if (/^\[[ \t]*\]$/.test(rest)) explicitEmpty.add(k);
    } else if (rest === "") header.set(k, []);
    else header.set(k, scalar(rest));
    key = k;
  }
  for (const [k, v] of header) if (Array.isArray(v) && v.length === 0 && !explicitEmpty.has(k)) header.set(k, null);
  return [header, lines.slice(end + 1).join("\n")];
}

function bareOk(s) {
  if (s === "" || s !== trim(s) || [...s].some((c) => c.charCodeAt(0) < 32 || c === "\x7f")) return false;
  if (DATE.test(s) || DATETIME.test(s)) return true;
  if ([...s].some((c) => SPECIAL.has(c)) || "-?".includes(s[0]) || YAMLISH.test(s)) return false;
  return true;
}

function render(v) {
  if (v === null) return "";
  if (v === true) return "true";
  if (v === false) return "false";
  if (v instanceof Num) return v.t;
  if (typeof v === "string") return bareOk(v) ? v : JSON.stringify(v).replaceAll("\x7f", "\\u007f");
  throw new CodecError("unsupported value");
}

const orderedKeys = (h) => [...FIRST.filter((k) => h.has(k)), ...[...h.keys()].filter((k) => !FIRST.includes(k)).sort()];

function canonBody(body) {
  body = body.replaceAll("\r\n", "\n").replace(/^\n+/, "").replace(/\n+$/, "");
  return body ? body + "\n" : "";
}

export function canonical(h, body) {
  const out = ["---"];
  for (const k of orderedKeys(h)) {
    const v = h.get(k);
    if (Array.isArray(v)) out.push(`${k}: [${v.map(render).join(", ")}]`);
    else { const r = render(v); out.push(`${k}:` + (r !== "" ? ` ${r}` : "")); }
  }
  out.push("---");
  const b = canonBody(body);
  return out.join("\n") + "\n" + (b ? "\n" + b : "");
}

export const contentHash = (h, b) => createHash("sha256").update(canonical(h, b), "utf8").digest("hex");

export function toJson(h) {
  const j = (v) => Array.isArray(v) ? "[" + v.map(j).join(",") + "]"
    : v === null ? "null" : v === true ? "true" : v === false ? "false" : v instanceof Num ? v.t : JSON.stringify(v);
  return "{" + orderedKeys(h).map((k) => JSON.stringify(k) + ":" + j(h.get(k))).join(",") + "}";
}

if (process.argv[2]) {
  const cases = JSON.parse(readFileSync(process.argv[2], "utf8"));
  let bad = 0;
  for (const c of cases) {
    let got;
    try {
      const [h, b] = parse(c.input);
      got = { canonical: canonical(h, b), hash: contentHash(h, b), row_header: toJson(h) };
    } catch (e) {
      if (!(e instanceof CodecError)) throw e;
      got = { error: true };
    }
    const ok = c.error ? got.error === true
      : !got.error && got.canonical === c.canonical && got.hash === c.hash && got.row_header === c.row_header;
    if (!ok) { bad++; console.log("MISMATCH", c.name, JSON.stringify(got).slice(0, 300)); }
  }
  console.log(`${cases.length - bad}/${cases.length} vectors agree`);
  process.exit(bad ? 1 : 0);
}
