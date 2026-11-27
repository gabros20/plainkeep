"""PKF 0.7 as PUBLISHED (docs/design/redesign/spec/pkf-0.7.md), verbatim, for the reproductions only.

DDL_07 is the §15.1 code block copied character for character (its last line is a comment: 0.7 does not
publish the trigger text). published_external_id() is §13 read literally: "pk_ followed by the first 20
base32 characters of SHA-256 over the vault id, a newline, and the claiming pair", the claiming pair being
"the smallest of the record's pairs after canonicalising each (system ASCII-lowercased, id byte-exact)".
"""
import base64
import hashlib

DDL_07 = """
CREATE TABLE pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);  -- format, epoch, storage:<type>, schema fingerprint
CREATE TABLE records(
  id        TEXT PRIMARY KEY,
  slug      TEXT NOT NULL,
  path      TEXT NOT NULL,                 -- the path the record would have as a file (§8.3)
  name_key  TEXT NOT NULL,                 -- §9.2, computed by the engine
  scope_key TEXT NOT NULL,                 -- '' for vault scope, else the name-keyed folder
  header    TEXT NOT NULL CHECK (json_valid(header)),
  body      TEXT NOT NULL,                 -- the canonical body (§7 step 5)
  rev       TEXT NOT NULL,                 -- the revision (§7)
  type      TEXT GENERATED ALWAYS AS (json_extract(header, '$.type'))   VIRTUAL,
  title     TEXT GENERATED ALWAYS AS (json_extract(header, '$.title'))  VIRTUAL,
  kind      TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind'))   VIRTUAL,
  status    TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL,
  CHECK (json_type(header, '$.id') IS 'text' AND json_extract(header, '$.id') IS id));
CREATE UNIQUE INDEX records_name ON records(scope_key, name_key);
CREATE TABLE pk_names(scope_key TEXT, name_key TEXT, kind TEXT, owner TEXT, path_key TEXT,
  PRIMARY KEY (scope_key, name_key));                                -- record | alias | asset
CREATE UNIQUE INDEX pk_names_path ON pk_names(path_key) WHERE kind <> 'alias';
CREATE TABLE pk_inbox(n INTEGER PRIMARY KEY, principal TEXT, op TEXT NOT NULL, request TEXT NOT NULL,
  token TEXT, idempotency_key TEXT, state TEXT NOT NULL DEFAULT 'pending', result TEXT);
-- for each engine table: BEFORE INSERT, UPDATE and DELETE triggers that call write_through_pk_inbox()
"""


def _ascii_lower(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def published_external_id(vault_id, pairs):
    canon = []
    for p in pairs:
        system, _, ext = p.partition(":")
        canon.append(_ascii_lower(system) + ":" + ext)
    claim = min(canon)
    h = hashlib.sha256((vault_id + "\n" + claim).encode("utf-8")).digest()
    return "pk_" + base64.b32encode(h).decode().lower()[:20]
