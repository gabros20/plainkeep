-- PKF 0.8 profile `tables`, schema version tables/1: the COMPLETE schema of a table database.
-- The engine executes this file as written (statements separated by a line holding only ";;"), then
-- the per-type views from tables-1-views.sql.tmpl, then sets PRAGMA application_id = 1347110449
-- ('PKF1') and PRAGMA user_version = 1 (advisory: .dump drops them and changing them does not move
-- schema_version). Schema verification compares sqlite_master with a database built from these two
-- files, and pkf_meta('profile') with 'tables/1'. There is no other DDL.
--
-- Engine-owned tables are guarded: a write needs write_through_pk_inbox(), which only the engine's
-- connection registers (SQLITE_INNOCUOUS, or trusted_schema=ON after verification). Every other
-- connection reads everything, writes pk_inbox rows only, and acquires tokens from pk_tokens.

CREATE TABLE pkf_meta(
  key   TEXT PRIMARY KEY NOT NULL,          -- format, profile, vault_id, epoch, intake
  value TEXT NOT NULL
) WITHOUT ROWID
;;
CREATE TABLE records(
  id        TEXT PRIMARY KEY NOT NULL CHECK (typeof(id) = 'text' AND id GLOB 'pk_?*'),
  slug      TEXT NOT NULL CHECK (typeof(slug) = 'text' AND length(slug) > 0),  -- as written, NFC
  path      TEXT NOT NULL,                  -- the path the record would have as a file (PKF 8.3)
  scope_key TEXT NOT NULL,                  -- '' = vault scope, else the name-keyed folder
  name_key  TEXT NOT NULL,                  -- PKF 9.2, computed by the engine
  package   TEXT CHECK (package IS NULL OR package GLOB 'pk_?*'),  -- placement, never a header key
  header    TEXT NOT NULL CHECK (json_valid(header) AND json_type(header) = 'object'),
  body      TEXT NOT NULL,                  -- the canonical body (PKF 7 step 5)
  hash      TEXT NOT NULL,                  -- content hash (PKF 7)
  rev       TEXT NOT NULL,                  -- SHA-256(NFC(slug) || 0x0A || hash), lowercase hex
  type      TEXT GENERATED ALWAYS AS (json_extract(header, '$.type'))   VIRTUAL,
  title     TEXT GENERATED ALWAYS AS (CASE WHEN json_type(header, '$.title') IN ('integer', 'real')
                 THEN header -> '$.title' ELSE json_extract(header, '$.title') END)  VIRTUAL,
  kind      TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind'))   VIRTUAL,
  status    TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL,
  CHECK (json_type(header, '$.id') IS 'text' AND json_extract(header, '$.id') IS id)
)
;;
CREATE UNIQUE INDEX records_name ON records(scope_key, name_key)
;;
CREATE INDEX records_type ON records(type)
;;
CREATE INDEX records_package ON records(package) WHERE package IS NOT NULL
;;
CREATE TABLE pk_names(
  scope_key TEXT NOT NULL,
  name_key  TEXT NOT NULL,
  kind      TEXT NOT NULL CHECK (kind IN ('record', 'alias', 'asset')),
  target    TEXT NOT NULL,                  -- record id, or the asset path
  raw       TEXT NOT NULL,                  -- the name as written
  path      TEXT NOT NULL,
  stem_key  TEXT NOT NULL,                  -- the name-keyed path without .md
  leaf_key  TEXT NOT NULL,
  file      INTEGER NOT NULL CHECK (file IN (0, 1)),
  PRIMARY KEY (scope_key, name_key)
) WITHOUT ROWID
;;
CREATE INDEX pk_names_target ON pk_names(target)
;;
CREATE INDEX pk_names_leaf ON pk_names(leaf_key)
;;
CREATE UNIQUE INDEX pk_names_path ON pk_names(stem_key) WHERE kind <> 'alias'
;;
CREATE TABLE pk_folders(key TEXT PRIMARY KEY NOT NULL, raw TEXT NOT NULL) WITHOUT ROWID
;;
CREATE TABLE pk_external(
  system_id TEXT PRIMARY KEY NOT NULL,      -- canonical pair: ASCII-lowercased system ':' id as written
  id        TEXT NOT NULL,
  claim     INTEGER NOT NULL DEFAULT 0 CHECK (claim IN (0, 1)),  -- 1 = the pair the id was derived from
  deleted   INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1))
) WITHOUT ROWID
;;
CREATE INDEX pk_external_id ON pk_external(id)
;;
CREATE TABLE pk_inbox(
  n               INTEGER PRIMARY KEY AUTOINCREMENT,
  principal       TEXT NOT NULL DEFAULT '' CHECK (typeof(principal) = 'text' AND length(principal) <= 200),
  op              TEXT NOT NULL CHECK (op IN ('create', 'put', 'delete', 'move')),
  request         TEXT NOT NULL CHECK (typeof(request) = 'text' AND length(CAST(request AS BLOB)) <= 1048576
                                       AND json_valid(request) AND json_type(request) = 'object'),
  token           TEXT CHECK (token IS NULL OR (typeof(token) = 'text' AND length(token) <= 4096)),
  idempotency_key TEXT CHECK (idempotency_key IS NULL OR (typeof(idempotency_key) = 'text'
                                       AND length(idempotency_key) BETWEEN 1 AND 200)),
  state           TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'applied', 'rejected')),
  result          TEXT CHECK (result IS NULL OR json_valid(result)),
  submitted       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  done            TEXT
)
;;
CREATE UNIQUE INDEX pk_inbox_idem ON pk_inbox(principal, idempotency_key) WHERE idempotency_key IS NOT NULL
;;
CREATE INDEX pk_inbox_pending ON pk_inbox(n) WHERE state = 'pending'
;;
CREATE TRIGGER pk_inbox_submit BEFORE INSERT ON pk_inbox
BEGIN
  SELECT RAISE(ABORT, 'pk_inbox: submit-shape: insert pending rows without a result')
   WHERE NEW.state IS NOT 'pending' OR NEW.result IS NOT NULL OR NEW.done IS NOT NULL;
  SELECT RAISE(ABORT, 'pk_inbox: queue-full')
   WHERE (SELECT count(*) FROM (SELECT 1 FROM pk_inbox WHERE state = 'pending' LIMIT 10000)) >= 10000;
  SELECT RAISE(ABORT, 'pk_inbox: idempotency-key-reused: same principal and key, different request')
   WHERE NEW.idempotency_key IS NOT NULL AND EXISTS (
     SELECT 1 FROM pk_inbox o WHERE o.principal = NEW.principal AND o.idempotency_key = NEW.idempotency_key
        AND (o.op IS NOT NEW.op OR o.token IS NOT NEW.token OR json(o.request) IS NOT json(NEW.request)));
  SELECT RAISE(IGNORE)
   WHERE NEW.idempotency_key IS NOT NULL AND EXISTS (
     SELECT 1 FROM pk_inbox o WHERE o.principal = NEW.principal AND o.idempotency_key = NEW.idempotency_key);
END
;;
CREATE TRIGGER records_id_immutable BEFORE UPDATE OF id ON records WHEN NEW.id IS NOT OLD.id
BEGIN SELECT RAISE(ABORT, 'records.id is immutable'); END
;;
CREATE TRIGGER pkf_meta_guard_i BEFORE INSERT ON pkf_meta BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pkf_meta_guard_u BEFORE UPDATE ON pkf_meta BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pkf_meta_guard_d BEFORE DELETE ON pkf_meta BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER records_guard_i BEFORE INSERT ON records BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER records_guard_u BEFORE UPDATE ON records BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER records_guard_d BEFORE DELETE ON records BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_names_guard_i BEFORE INSERT ON pk_names BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_names_guard_u BEFORE UPDATE ON pk_names BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_names_guard_d BEFORE DELETE ON pk_names BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_folders_guard_i BEFORE INSERT ON pk_folders BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_folders_guard_u BEFORE UPDATE ON pk_folders BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_folders_guard_d BEFORE DELETE ON pk_folders BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_external_guard_i BEFORE INSERT ON pk_external BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_external_guard_u BEFORE UPDATE ON pk_external BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_external_guard_d BEFORE DELETE ON pk_external BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_inbox_guard_u BEFORE UPDATE ON pk_inbox BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_inbox_guard_d BEFORE DELETE ON pk_inbox BEGIN SELECT write_through_pk_inbox(); END
;;
-- Tokens for every row, readable by any tool. Opaque to tools; the engine parses them.
CREATE VIEW pk_tokens(id, token) AS
  SELECT r.id, 'pkt1.t.' || m.value || '.' || r.id || '.' || r.rev || '.' || lower(hex(r.path))
  FROM records r JOIN pkf_meta m ON m.key = 'epoch'
;;
-- Operation status, by inbox number or by (principal, idempotency_key): pending | applied | rejected.
CREATE VIEW pk_status(n, principal, idempotency_key, op, state, error, id, token, result) AS
  SELECT n, principal, idempotency_key, op, state, json_extract(result, '$.error'),
         json_extract(result, '$.id'), json_extract(result, '$.token'), result
  FROM pk_inbox
;;
-- Convenience values: SQL types, numbers may be REAL (lossy above 2^63 and for long decimals).
CREATE VIEW pk_fields(id, key, type, value) AS
  SELECT r.id, j.key, j.type, j.value FROM records r, json_each(r.header) j
;;
-- Exact values: TEXT. Strings decoded; numbers as their exact decimal text from the header; true/false
-- as text; null as NULL; lists as their JSON text. Never passes a number through a binary float.
CREATE VIEW pk_fields_exact(id, key, type, value) AS
  SELECT r.id, j.key, j.type,
         CASE j.type WHEN 'text' THEN j.value WHEN 'null' THEN NULL WHEN 'true' THEN 'true'
                     WHEN 'false' THEN 'false' ELSE r.header -> j.fullkey END
  FROM records r, json_each(r.header) j
