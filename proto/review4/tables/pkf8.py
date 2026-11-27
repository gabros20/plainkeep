"""R21 pure functions (staged for PKF 0.8): revision, external ids, tokens, exact JSON, encodings.

Everything here is a function of its arguments. codec.py (copied unchanged from proto/kernel) supplies
the header grammar and the canonical form; this module changes only what R21 changes:

- revision = SHA-256( NFC(slug) || "\\n" || content hash ), the slug AS WRITTEN (no case folding). A
  rename that changes only case is a new revision in both encodings;
- the external id: one domain-separated byte string, the claiming pair named by the connector at
  ingestion (never "the smallest of the current set");
- a token any SQL client can read from the pk_tokens view, which the engine parses;
- exact JSON decoding: duplicate keys refused, numbers kept as exact decimal text (codec.Num);
- package membership is placement (the folder for a file, the `package` column for a row), so
  Files <-> Tables conversion never adds or removes a header key.
"""
import base64
import hashlib
import json
import re
import unicodedata
from decimal import Decimal

import codec

SYSTEM = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+_-]{0,63}$")
ID_DOMAIN = b"pkf-external-id/1"
TOKEN_PREFIX = "pkt1."


class FormatError(ValueError):
    def __init__(self, code, **detail):
        super().__init__(code)
        self.code = code
        self.detail = detail


# ------------------------------------------------------------------ revision
def nfc(s):
    return unicodedata.normalize("NFC", s)


def revision(slug, header, body):
    return hashlib.sha256((nfc(slug) + "\n" + codec.content_hash(header, body)).encode("utf-8")).hexdigest()


def revision_from_hash(slug, content_hash):
    return hashlib.sha256((nfc(slug) + "\n" + content_hash).encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ external ids
def ascii_lower(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def canon_pair(pair):
    """'system:id' -> canonical pair. system: ASCII [A-Za-z0-9][A-Za-z0-9.+_-]{0,63}, lowercased ASCII-only;
    id: 1..1024 UTF-8 bytes, byte-exact (no case folding, no normalisation), no U+0000."""
    if not isinstance(pair, str):
        raise FormatError("bad-external-id", value=repr(pair))
    system, sep, ext = pair.partition(":")
    if not sep or not SYSTEM.match(system) or not ext or "\x00" in ext or len(ext.encode("utf-8")) > 1024:
        raise FormatError("bad-external-id", value=pair)
    return ascii_lower(system) + ":" + ext


def external_id(vault_id, claim):
    """pk_ + first 20 chars of lowercase RFC 4648 base32 of
    SHA-256( "pkf-external-id/1" 0x00 UTF-8(vault_id) 0x00 UTF-8(canonical claiming pair) )."""
    if not vault_id or "\x00" in vault_id:
        raise FormatError("bad-vault-id", value=vault_id)
    msg = ID_DOMAIN + b"\x00" + vault_id.encode("utf-8") + b"\x00" + canon_pair(claim).encode("utf-8")
    return "pk_" + base64.b32encode(hashlib.sha256(msg).digest()).decode("ascii").lower()[:20]


# ------------------------------------------------------------------ tokens
def make_token(epoch, rid, rev, path):
    """Same text as the pk_tokens view: pkt1.t.<epoch>.<id>.<rev>.<lowercase hex of UTF-8 path>."""
    return f"{TOKEN_PREFIX}t.{epoch}.{rid}.{rev}.{path.encode('utf-8').hex()}"


def parse_token(tok):
    if not isinstance(tok, str) or not tok.startswith(TOKEN_PREFIX):
        raise FormatError("bad-token")
    parts = tok[len(TOKEN_PREFIX):].split(".")
    if len(parts) != 5 or parts[0] != "t" or not parts[1].isdigit() or not re.fullmatch(r"[0-9a-f]{64}", parts[3]):
        raise FormatError("bad-token")
    try:
        path = bytes.fromhex(parts[4]).decode("utf-8")
    except ValueError:
        raise FormatError("bad-token") from None
    return {"storage": "table", "epoch": int(parts[1]), "id": parts[2], "rev": parts[3], "path": path}


# ------------------------------------------------------------------ exact JSON
def _no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise FormatError("duplicate-key", key=k)
        d[k] = v
    return d


def _num(s):
    if "e" in s or "E" in s:
        d = Decimal(s)
        if not d.is_finite():
            raise FormatError("bad-number", value=s)
        return codec.Num(codec.canon_number(format(d, "f")))
    return codec.Num(s)


def _reject_const(s):
    raise FormatError("bad-number", value=s)


def exact_loads(text):
    """JSON -> Python with exact numbers (codec.Num) and duplicate keys refused at every level."""
    try:
        return json.loads(text, object_pairs_hook=_no_dupes, parse_int=_num, parse_float=_num,
                          parse_constant=_reject_const)
    except FormatError:
        raise
    except (ValueError, TypeError) as e:
        raise FormatError("invalid-json", detail=str(e)) from None


def _value(v, key):
    if v is None or isinstance(v, (bool, codec.Num)):
        return v
    if isinstance(v, int):
        return codec.Num(str(v))
    if isinstance(v, Decimal):
        if not v.is_finite():
            raise FormatError("bad-number", key=key)
        return codec.Num(codec.canon_number(format(v, "f")))
    if isinstance(v, float):
        raise FormatError("inexact-number", key=key, hint="pass int, Decimal or codec.Num, never float")
    if isinstance(v, str):
        if any(0xD800 <= ord(c) <= 0xDFFF for c in v):
            raise FormatError("lone-surrogate", key=key)
        return v
    raise FormatError("invalid-value", key=key, value=repr(v)[:80])


def normalize_header(h):
    """Header dict -> {key: str | Num | bool | None | [scalars]}; numbers exact; nothing nested."""
    if not isinstance(h, dict):
        raise FormatError("invalid-record", detail="header is not an object")
    if len(h) > 256:
        raise FormatError("request-too-large", detail="more than 256 header keys")
    out = {}
    for k, v in h.items():
        if not isinstance(k, str) or not codec.KEY.match(k):
            raise FormatError("bad-key", key=k)
        if isinstance(v, list):
            if len(v) > 1000:
                raise FormatError("request-too-large", key=k, detail="list longer than 1000")
            items = [_value(x, k) for x in v]
            if any(x is None for x in items):
                raise FormatError("invalid-value", key=k, detail="null list item")
            out[k] = items
        else:
            out[k] = _value(v, k)
    return out


# ------------------------------------------------------------------ the two encodings
def file_to_record(relpath, data, package_folder=None):
    """A Markdown file -> the encoding-independent record. The slug is the file name (NFC); package
    membership is the folder, never a header key."""
    header, body = codec.parse(data)
    leaf = relpath.rsplit("/", 1)[-1]
    slug = nfc(leaf[:-3] if leaf.endswith(".md") else leaf)
    return {"header": header, "body": codec.canon_body(body), "slug": slug}


def record_to_row(rec):
    h = normalize_header(rec["header"])
    return {"header": codec.to_json(h), "body": codec.canon_body(rec["body"]), "slug": nfc(rec["slug"]),
            "hash": codec.content_hash(h, rec["body"]), "rev": revision(rec["slug"], h, rec["body"])}


def row_to_record(header_json, body, slug):
    return {"header": exact_loads(header_json), "body": body, "slug": slug}


def record_to_file(rec):
    return codec.canonical(normalize_header(rec["header"]), rec["body"]).encode("utf-8")
