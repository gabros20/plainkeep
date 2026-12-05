"""Executes Appendix B of PKF 0.11 (the tables/2 schema) in SQLite and checks what changed from tables/1:
rows have `name` and `path_key`, a unique index on `path_key`, and no name registry (pk_names), no slug, no scope.
Run: PYTHONDONTWRITEBYTECODE=1 python3 proto/review6/tables2_check.py"""
import sqlite3, sys
from pathlib import Path
spec = (Path(__file__).resolve().parents[2] / "docs/design/redesign/spec/pkf-0.11.md").read_text()
b = spec[spec.index("## Appendix B."):]
sql = b[b.index("```sql") + 6: b.index("```", b.index("```sql") + 6)]
db = sqlite3.connect(":memory:")
db.create_function("write_through_pk_inbox", 0, lambda: None)  # the engine-only guard function
n = 0
for stmt in sql.split("\n;;\n"):
    s = "\n".join(l for l in stmt.splitlines() if not l.strip().startswith("--")).strip()
    if s:
        db.execute(s); n += 1
cols = [r[1] for r in db.execute("PRAGMA table_xinfo(records)")]
tables = {r[0] for r in db.execute("select name from sqlite_master where type='table'")}
idx = {r[0]: r[1] for r in db.execute("select name, sql from sqlite_master where type='index' and sql is not null")}
checks = {
    "statements executed": n > 25,
    "records has name and path_key": {"name", "path_key"} <= set(cols),
    "records has no slug, scope_key, name_key or title": not ({"slug", "scope_key", "name_key", "title"} & set(cols)),
    "path_key unique": "records_path" in idx and "UNIQUE" in idx["records_path"].upper(),
    "no pk_names table": "pk_names" not in tables,
    "pk_folders kept": "pk_folders" in tables,
    "profile is tables/2": "'tables/2'" in sql or "tables/2" in sql,
}
db.execute("INSERT INTO records(id, name, path, path_key, header, body, hash, rev) VALUES "
           "('pk_aaaaaaaaaaaaaaaaaaaa', 'Kitchen plan', 'Notes/Kitchen plan.md', 'notes/kitchen plan.md', "
           "'{\"id\":\"pk_aaaaaaaaaaaaaaaaaaaa\",\"type\":\"note\"}', '', 'h', 'r')")
try:
    db.execute("INSERT INTO records(id, name, path, path_key, header, body, hash, rev) VALUES "
               "('pk_bbbbbbbbbbbbbbbbbbbb', 'kitchen plan', 'notes/kitchen plan.md', 'notes/kitchen plan.md', "
               "'{\"id\":\"pk_bbbbbbbbbbbbbbbbbbbb\"}', '', 'h', 'r')")
    checks["a second row with the same path key is refused"] = False
except sqlite3.IntegrityError:
    checks["a second row with the same path key is refused"] = True
for k, v in checks.items():
    print(("PASS " if v else "FAIL ") + k)
sys.exit(0 if all(checks.values()) else 1)
