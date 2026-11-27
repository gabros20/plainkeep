"""The PUBLISHED PKF 0.6 table DDL (pkf-0.6.md §8), verbatim, for the reproductions only."""
import secrets

DDL_06 = """
CREATE TABLE pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE records(
  id     TEXT PRIMARY KEY,
  slug   TEXT NOT NULL,
  path   TEXT NOT NULL,
  header TEXT NOT NULL CHECK (json_valid(header)),
  body   TEXT NOT NULL,
  rev    TEXT NOT NULL,
  dirty  INTEGER NOT NULL DEFAULT 1,
  seq    INTEGER NOT NULL DEFAULT 0,
  type   TEXT GENERATED ALWAYS AS (json_extract(header, '$.type'))   VIRTUAL,
  title  TEXT GENERATED ALWAYS AS (json_extract(header, '$.title'))  VIRTUAL,
  kind   TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind'))   VIRTUAL,
  status TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL);
CREATE UNIQUE INDEX records_slug ON records(slug COLLATE NOCASE);
CREATE TRIGGER records_external AFTER UPDATE OF header, body, slug, path ON records
  WHEN NEW.seq = OLD.seq BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END;
"""


def random_id():
    return "pk_" + secrets.token_hex(10)
