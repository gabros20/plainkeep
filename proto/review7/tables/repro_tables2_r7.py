"""Reproduce the two D8 gaps in the unchanged PKF 0.11 schema/template."""
from pathlib import Path
import json
import sqlite3


ROOT = Path(__file__).resolve().parent
SPEC = ROOT / "v11/docs/design/redesign/spec/pkf-0.11.md"
OLD_TEMPLATE = ROOT / "v11/proto/review4/tables/tables-1-views.sql.tmpl"


def schema_sql():
    text = SPEC.read_text(encoding="utf-8")
    appendix = text[text.index("## Appendix B."):]
    start = appendix.index("```sql") + len("```sql")
    end = appendix.index("```", start)
    return appendix[start:end]


def new_database():
    db = sqlite3.connect(":memory:")
    db.create_function("write_through_pk_inbox", 0, lambda: None)
    for statement in schema_sql().split("\n;;\n"):
        statement = "\n".join(
            line for line in statement.splitlines()
            if not line.strip().startswith("--")
        ).strip()
        if statement:
            db.execute(statement)
    return db


def old_view_reproduction():
    db = new_database()
    template = OLD_TEMPLATE.read_text(encoding="utf-8")
    rendered = template.replace("{type}", "note").replace("{cols}", "").replace("{exact_cols}", "")
    for statement in rendered.split("\n;;\n"):
        statement = statement.strip()
        if statement:
            db.execute(statement)
    errors = []
    for view in ("t_note", "t_note_exact"):
        try:
            db.execute(f'SELECT * FROM "{view}"').fetchall()
            errors.append(f"{view}: query unexpectedly succeeded")
        except sqlite3.OperationalError as exc:
            errors.append(f"{view}: {exc}")
    return errors


def cross_store_reproduction():
    db = new_database()
    file_path = "Notes/Kitchen plan.md"
    file_key = "notes/kitchen plan.md"
    disk_files = {file_key: file_path}
    row_id = "pk_aaaaaaaaaaaaaaaaaaaa"
    header = json.dumps({"id": row_id, "type": "note"}, separators=(",", ":"))
    db.execute(
        "INSERT INTO records(id, name, path, path_key, header, body, hash, rev) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (row_id, "Kitchen plan", file_path, file_key, header, "", "h", "r"),
    )
    row_count = db.execute("SELECT count(*) FROM records").fetchone()[0]
    return file_path, disk_files, row_count


if __name__ == "__main__":
    for line in old_view_reproduction():
        print(line)
    file_path, disk_files, row_count = cross_store_reproduction()
    print(f"disk fixture: {file_path!r} (key={next(iter(disk_files))!r})")
    print(f"row with same key inserted: {row_count == 1} (records={row_count})")
