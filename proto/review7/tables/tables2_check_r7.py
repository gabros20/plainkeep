"""D8 probe: tables/2 views, exact values, and mixed-store commit authority.

Run from this directory with:
    PYTHONDONTWRITEBYTECODE=1 python3 -B tables2_check_r7.py

This executes the copied PKF 0.11 Appendix B and a generated tables/2 view template.
The mixed-store commit coordinator below is a model of the proposed Core contract,
not an implementation or host measurement.
"""
from hashlib import sha256
import json
import platform
import re
import sqlite3
import unicodedata
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SPEC = ROOT / "v11/docs/design/redesign/spec/pkf-0.11.md"
TEMPLATE = ROOT / "tables-2-views.sql.tmpl"
BASE_COLUMNS = ("id", "name", "path", "rev")
TYPE_RE = re.compile(r"[a-z][a-z0-9_]*\Z")
TYPE_PROPERTY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*\Z")
CHECK_COUNT = 0


def check(label, condition, detail=""):
    global CHECK_COUNT
    CHECK_COUNT += 1
    print(f"{'PASS' if condition else 'FAIL'} {label}" + (f": {detail}" if detail else ""))
    return bool(condition)


def sql_string(value):
    return "'" + value.replace("'", "''") + "'"


def sql_identifier(value):
    return '"' + value.replace('"', '""') + '"'


def sqlite_identifier_key(value):
    # SQLite identifier matching folds ASCII letters only.
    return "".join(chr(ord(char) + 32) if "A" <= char <= "Z" else char for char in value)


def path_expr(property_name):
    # json_quote produces a correctly quoted JSON object key for SQLite's JSON path.
    return "'$.' || json_quote(" + sql_string(property_name) + ")"


def property_projection(property_name, exact=False):
    identifier = sql_identifier(property_name)
    path = path_expr(property_name)
    if not exact:
        return f"json_extract(header, {path}) AS {identifier}"
    return (
        f"CASE json_type(header, {path}) "
        f"WHEN 'text' THEN json_extract(header, {path}) "
        "WHEN 'null' THEN NULL WHEN 'true' THEN 'true' WHEN 'false' THEN 'false' "
        f"ELSE header -> ({path}) END AS {identifier}"
    )


def render_type_views(type_name, properties):
    if not TYPE_RE.fullmatch(type_name):
        raise ValueError(f"bad type name: {type_name!r}")
    ordered = sorted(set(properties))
    if len(ordered) != len(properties):
        raise ValueError(f"duplicate property in {type_name}")
    if any(not TYPE_PROPERTY_RE.fullmatch(property_name) for property_name in ordered):
        raise ValueError(f"bad type contract property name: {type_name}")
    reserved = {sqlite_identifier_key(name) for name in BASE_COLUMNS}
    seen = set()
    for property_name in ordered:
        key = sqlite_identifier_key(property_name)
        if key in reserved or key in seen:
            raise ValueError(f"property collides under SQLite identifier matching: {property_name!r}")
        seen.add(key)
    template = TEMPLATE.read_text(encoding="utf-8")
    cols = "".join(",\n    " + property_projection(p) for p in ordered)
    exact_cols = "".join(",\n    " + property_projection(p, exact=True) for p in ordered)
    return (template
            .replace("{type_literal}", sql_string(type_name))
            .replace("{type}", type_name)
            .replace("{cols}", cols)
            .replace("{exact_cols}", exact_cols))


def render_all_views(type_properties):
    owners = {}
    for type_name in sorted(type_properties):
        for view_name in (f"t_{type_name}", f"t_{type_name}_exact"):
            key = sqlite_identifier_key(view_name)
            if key in owners:
                raise ValueError(
                    f"generated view-name collision {view_name}: "
                    f"types {owners[key]!r} and {type_name!r}"
                )
            owners[key] = type_name
    return "\n;;\n".join(
        render_type_views(type_name, type_properties[type_name]).strip()
        for type_name in sorted(type_properties)
    )


def appendix_sql():
    text = SPEC.read_text(encoding="utf-8")
    appendix = text[text.index("## Appendix B."):]
    start = appendix.index("```sql") + len("```sql")
    end = appendix.index("```", start)
    return appendix[start:end]


def appendix_sql_with_byte_hash():
    sql = appendix_sql()
    old_rev = "  rev       TEXT NOT NULL,                  -- SHA-256(NFC(path) || 0x0A || hash), lowercase hex (PKF 7)"
    new_rev = (
        old_rev + "\n"
        "  byte_hash TEXT NOT NULL CHECK (typeof(byte_hash) = 'text' AND length(byte_hash) = 64\n"
        "                                 AND byte_hash NOT GLOB '*[^0-9a-f]*'), -- engine row-byte precondition"
    )
    old_token = "'pkt1.t.' || m.value || '.' || r.id || '.' || r.rev || '.' || lower(hex(r.path))"
    new_token = "'pkt2.t.' || m.value || '.' || r.id || '.' || r.rev || '.' || lower(hex(r.path)) || '.' || r.byte_hash"
    if sql.count(old_rev) != 1 or sql.count(old_token) != 1:
        raise ValueError("copied Appendix B changed; review the exact row-hash patch")
    return sql.replace(old_rev, new_rev).replace(old_token, new_token)


def execute_statements(db, sql):
    count = 0
    for statement in sql.split("\n;;\n"):
        statement = "\n".join(
            line for line in statement.splitlines()
            if not line.strip().startswith("--")
        ).strip()
        if statement:
            db.execute(statement)
            count += 1
    return count


def new_db(type_properties):
    db = sqlite3.connect(":memory:")
    # The DDL's guards are engine-only in production; this fixture only builds the schema.
    db.create_function("write_through_pk_inbox", 0, lambda: None)
    base_statements = execute_statements(db, appendix_sql())
    dynamic_statements = execute_statements(db, render_all_views(type_properties))
    return db, base_statements, dynamic_statements


def insert_record(db, record_id, name, path, path_key, header, body=""):
    db.execute(
        "INSERT INTO records(id,name,path,path_key,header,body,hash,rev) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (record_id, name, path, path_key, header, body, "content-hash", "semantic-rev"),
    )


def collision_key(path):
    # The fixture uses ASCII path components; production uses PKF's pinned Unicode 16 key.
    return "/".join(
        unicodedata.normalize("NFC", unicodedata.normalize("NFD", part).casefold())
        for part in path.split("/")
    )


class CommitCoordinatorModel:
    """One Core authority model; the active contract (or verified transition) chooses storage."""

    def __init__(self, db, type_contracts, disk_files, transition_state=None):
        self.db = db
        self.type_contracts = type_contracts
        self.disk_files = disk_files
        self.transition_state = transition_state or {}

    def route(self, type_name):
        # Transition state takes precedence only after it has been verified.
        if type_name is None:
            return "file"  # an ordinary untyped note has no table contract
        if type_name in self.transition_state:
            transition = self.transition_state[type_name]
            if not transition.get("verified"):
                return None
            storage = transition.get("storage")
        else:
            contract = self.type_contracts.get(type_name)
            if contract is None:
                return None
            storage = contract.get("storage", "files")
        if storage == "table":
            return "row"
        if storage in ("file", "files"):
            return "file"
        return None

    def occupied_keys(self):
        file_keys = {value["path_key"] for value in self.disk_files.values()}
        row_keys = {row[0] for row in self.db.execute("SELECT path_key FROM records")}
        return file_keys | row_keys

    def create(self, type_name, record_id, name, path, header, requested_store=None):
        route = self.route(type_name)
        if route is None:
            return {"status": "held", "error": "storage-authority-unknown"}
        if requested_store is not None and requested_store != route:
            return {"status": "refused", "error": "storage-contract-mismatch"}
        key = collision_key(path)
        if key in self.occupied_keys():
            return {"status": "refused", "error": "cross-store-path-collision"}
        if record_id in self.disk_files or self.db.execute(
            "SELECT 1 FROM records WHERE id=?", (record_id,)
        ).fetchone():
            return {"status": "refused", "error": "duplicate-id"}
        if route == "row":
            insert_record(self.db, record_id, name, path, key, header)
        else:
            self.disk_files[record_id] = {"name": name, "path": path, "path_key": key}
        return {"status": "committed", "store": route}

    def row_target(self, record_id):
        row = self.db.execute(
            "SELECT id,name,path FROM records WHERE id=?", (record_id,)
        ).fetchone()
        if row is None:
            return None
        return {"kind": "row", "id": row[0], "name": row[1], "clickable_path": None}

    def native_target(self, name):
        # Obsidian navigation sees the disk inventory, never the row table's hypothetical path.
        matches = [item for item in self.disk_files.values() if item["name"].casefold() == name.casefold()]
        return matches[0]["path"] if len(matches) == 1 else None


def row_precondition_hash(values):
    """Model the byte precondition proposal over length-framed stored SQLite text fields."""
    payload = bytearray(b"pkf-row-precondition/1\0")
    for value in values:
        encoded = value.encode("utf-8")
        payload.extend(len(encoded).to_bytes(8, "big"))
        payload.extend(encoded)
    return sha256(payload).hexdigest()


def run_views_probe():
    failures = 0
    type_properties = {
        "bare": [],
        "empty": ["value"],
        "measurement": ["active", "absent", "falsehood", "large", "nullable", "precise", "text", "weird-name"],
    }
    rendered_1 = render_all_views(type_properties)
    rendered_2 = render_all_views(type_properties)
    check("generated view text repeats identically", rendered_1 == rendered_2)
    def invalid_projection(properties):
        try:
            render_type_views("invalid", properties)
            return False
        except ValueError:
            return True
    check("table projection rejects names colliding with base columns",
          all(invalid_projection([name]) for name in ("id", "NAME", "Path", "rev")))
    check("table projection rejects aliases that collide under SQLite matching",
          invalid_projection(["Status", "status"]))
    check("table contract property names follow the ASCII identifier grammar",
          invalid_projection(["caf\u00e9"]) and invalid_projection(["weird.name"]))
    check("table contract property grammar permits hyphens", not invalid_projection(["weird-name"]))
    try:
        render_all_views({"task": [], "task_exact": []})
        colliding_view_set_held = False
    except ValueError as exc:
        colliding_view_set_held = "t_task_exact" in str(exc) and "task" in str(exc) and "task_exact" in str(exc)
    check("task/task_exact view-name collision is held with a diagnostic", colliding_view_set_held)
    check("each colliding type name remains valid by itself",
          all(render_all_views({name: []}) for name in ("task", "task_exact")))

    db, base_n, dynamic_n = new_db(type_properties)
    check("published Appendix B executed", base_n > 25, f"{base_n} statements")
    check("generated type view count", dynamic_n == 2 * len(type_properties), f"{dynamic_n} statements")
    check("schema is tables/2 without old columns", "slug" not in appendix_sql() and "package" not in appendix_sql())

    db.execute("INSERT INTO pkf_meta(key,value) VALUES ('epoch','1')")
    measure_id = "pk_aaaaaaaaaaaaaaaaaaaa"
    measurement_header = (
        '{"id":"pk_aaaaaaaaaaaaaaaaaaaa","type":"measurement",'
        '"large":12345678901234567890,'
        '"precise":0.1000000000000000055511151231257827,'
        '"text":"Exact","active":true,"falsehood":false,"nullable":null,"weird-name":"punctuated",'
        '"odd\\\"key":12345678901234567890}'
    )
    insert_record(db, measure_id, "Measure A", "Data/Measure A.md", "data/measure a.md", measurement_header)
    bare_id = "pk_bbbbbbbbbbbbbbbbbbbb"
    insert_record(db, bare_id, "Bare A", "Data/Bare A.md", "data/bare a.md",
                  '{"id":"pk_bbbbbbbbbbbbbbbbbbbb","type":"bare"}')

    expected_columns = ["id", "name", "path", "rev", *sorted(type_properties["measurement"])]
    for view in ("t_measurement", "t_measurement_exact"):
        actual_columns = [row[1] for row in db.execute(f"PRAGMA table_info({sql_identifier(view)})")]
        failures += not check(f"{view} required column order", actual_columns == expected_columns,
                              repr(actual_columns))
        failures += not check(f"{view} drops tables/1 columns", not ({"slug", "package"} & set(actual_columns)))
    for view in ("t_bare", "t_bare_exact"):
        actual_columns = [row[1] for row in db.execute(f"PRAGMA table_info({sql_identifier(view)})")]
        failures += not check(f"{view} supports no declared properties", actual_columns == list(BASE_COLUMNS),
                              repr(actual_columns))
    failures += not check("empty type returns no records", db.execute("SELECT count(*) FROM t_empty").fetchone()[0] == 0)
    failures += not check("populated types are filtered", db.execute("SELECT count(*) FROM t_measurement").fetchone()[0] == 1
                          and db.execute("SELECT count(*) FROM t_bare").fetchone()[0] == 1)

    exact_row = db.execute(
        'SELECT large,precise,text,active,falsehood,nullable,absent,"weird-name" FROM t_measurement_exact'
    ).fetchone()
    failures += not check(
        "exact view preserves large integer and decimal digits",
        exact_row[:2] == ("12345678901234567890", "0.1000000000000000055511151231257827"),
        repr(exact_row[:2]),
    )
    failures += not check("exact view preserves scalar forms",
                          exact_row[2:] == ("Exact", "true", "false", None, None, "punctuated"), repr(exact_row[2:]))
    convenience_row = db.execute("SELECT large,precise FROM t_measurement").fetchone()
    failures += not check("convenience view returns SQLite numeric values",
                          all(isinstance(value, float) for value in convenience_row), repr(convenience_row))
    fields = {row[0]: (row[1], row[2]) for row in db.execute(
        "SELECT key,type,value FROM pk_fields_exact WHERE id=?", (measure_id,)
    )}
    failures += not check("pk_fields_exact distinguishes explicit null from absent key",
                          fields.get("nullable") == ("null", None) and "absent" not in fields,
                          repr((fields.get("nullable"), fields.get("absent"))))
    failures += not check("inherited quoted-unknown-key base-view limitation is reproduced",
                          fields.get('odd"key') == ("integer", None), repr(fields.get('odd"key')))

    view_names = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='view' ORDER BY name")]
    query_errors = []
    for view in view_names:
        try:
            db.execute(f"SELECT * FROM {sql_identifier(view)} LIMIT 0")
        except sqlite3.Error as exc:
            query_errors.append((view, str(exc)))
    failures += not check("every generated and fixed view is queryable", not query_errors,
                          repr(query_errors))
    failures += not check("expected fixed and type views exist",
                          len(view_names) == 4 + 2 * len(type_properties), repr(view_names))

    db2, _, _ = new_db(type_properties)
    views_1 = list(db.execute("SELECT name,sql FROM sqlite_master WHERE type='view' ORDER BY name"))
    views_2 = list(db2.execute("SELECT name,sql FROM sqlite_master WHERE type='view' ORDER BY name"))
    failures += not check("repeated generation installs identical views", views_1 == views_2)
    return failures, db


def run_storage_probe(db):
    failures = 0
    row_id = "pk_cccccccccccccccccccc"
    file_id = "pk_dddddddddddddddddddd"
    disk_files = {
        file_id: {"name": "Kitchen plan", "path": "Notes/Kitchen plan.md",
                  "path_key": collision_key("Notes/Kitchen plan.md")}
    }
    contracts = {
        "measurement": {"storage": "table"},
        "note": {"properties": ["id", "Name", "name", "rev"]},
        "broken": {"storage": "row"},
    }
    coordinator = CommitCoordinatorModel(db, contracts, disk_files)
    colliding_header = json.dumps({"id": row_id, "type": "measurement"}, separators=(",", ":"))
    collision_result = coordinator.create(
        "measurement", row_id, "Kitchen plan", "notes/Kitchen plan.md", colliding_header
    )
    failures += not check("same collision key across file and row is refused",
                          collision_result == {"status": "refused", "error": "cross-store-path-collision"},
                          repr(collision_result))
    failures += not check("refusal leaves row inventory unchanged",
                          db.execute("SELECT 1 FROM records WHERE id=?", (row_id,)).fetchone() is None)
    wrong_route = coordinator.create("measurement", row_id, "Reading 1", "Data/Reading 1.md",
                                     colliding_header, requested_store="file")
    failures += not check("per-write route cannot override type contract",
                          wrong_route == {"status": "refused", "error": "storage-contract-mismatch"},
                          repr(wrong_route))
    unknown = coordinator.create("untyped", "pk_ffffffffffffffffffff", "No route", "Data/No route.md",
                                 '{"id":"pk_ffffffffffffffffffff","type":"untyped"}')
    failures += not check("unknown storage authority is held without a fallback",
                          unknown == {"status": "held", "error": "storage-authority-unknown"}, repr(unknown))
    broken = coordinator.create("broken", "pk_gggggggggggggggggggg", "Broken", "Data/Broken.md",
                                '{"id":"pk_gggggggggggggggggggg","type":"broken"}')
    failures += not check("inconsistent type storage rule is held",
                          broken == {"status": "held", "error": "storage-authority-unknown"}, repr(broken))
    untyped = coordinator.create(None, "pk_hhhhhhhhhhhhhhhhhhhh", "Plain note", "Notes/Plain note.md",
                                 '{"id":"pk_hhhhhhhhhhhhhhhhhhhh","Name":"A","name":"B"}')
    failures += not check("ordinary untyped note uses file store",
                          untyped == {"status": "committed", "store": "file"}, repr(untyped))
    during_cutover = CommitCoordinatorModel(
        db, contracts, coordinator.disk_files,
        transition_state={"measurement": {"storage": "files", "verified": True}},
    )
    failures += not check("verified transition route takes precedence over active type contract",
                          during_cutover.route("measurement") == "file", during_cutover.route("measurement"))

    unique_row_path = "Data/Reading 1.md"
    row_header = json.dumps({"id": row_id, "type": "measurement"}, separators=(",", ":"))
    row_result = coordinator.create("measurement", row_id, "Reading 1", unique_row_path, row_header)
    file_result = coordinator.create("note", "pk_eeeeeeeeeeeeeeeeeeee", "Meeting notes",
                                     "Notes/Meeting notes.md",
                                     '{"id":"pk_eeeeeeeeeeeeeeeeeeee","type":"note","Name":"A","name":"B"}')
    failures += not check("successful row commit follows explicit table opt-in and names store in receipt",
                          row_result == {"status": "committed", "store": "row"}, repr(row_result))
    failures += not check("successful file commit follows active contract file default and names store in receipt",
                          file_result == {"status": "committed", "store": "file"}, repr(file_result))
    file_ids = set(coordinator.disk_files)
    row_ids = {row[0] for row in db.execute("SELECT id FROM records")}
    file_keys = {row["path_key"] for row in coordinator.disk_files.values()}
    row_keys = {row[0] for row in db.execute("SELECT path_key FROM records")}
    failures += not check("mixed inventory has zero double placements",
                          not file_ids.intersection(row_ids) and not file_keys.intersection(row_keys),
                          f"ids={file_ids & row_ids}, paths={file_keys & row_keys}")

    target = coordinator.row_target(row_id)
    failures += not check("row id returns engine-only row target",
                          target == {"kind": "row", "id": row_id, "name": "Reading 1", "clickable_path": None},
                          repr(target))
    failures += not check("native links resolve disk files only",
                          coordinator.native_target("Kitchen plan") == "Notes/Kitchen plan.md"
                          and coordinator.native_target("Reading 1") is None)
    return failures


def run_row_precondition_probe(db):
    # Current tables/2 token exposes semantic rev and path, but not a distinct byte precondition.
    failures = 0
    current = db.execute("SELECT token FROM pk_tokens WHERE id='pk_aaaaaaaaaaaaaaaaaaaa'").fetchone()[0]
    current_parts = current.split(".")
    print(f"GAP current row token has {len(current_parts)} fields (pkt1.t.<epoch>.<id>.<rev>.<path-hex>); no distinct byte hash")
    values_a = ("id", "name", "path", "path_key", '{"type":"x"}', "", "hash", "rev")
    values_b = ("id", "name", "path", "path_key", '{ "type" : "x" }', "", "hash", "rev")
    digest_a = row_precondition_hash(values_a)
    digest_b = row_precondition_hash(values_b)
    semantically_equal = json.loads(values_a[4]) == json.loads(values_b[4])
    failures += not check("byte precondition model detects semantic-equal stored-byte drift",
                          semantically_equal and digest_a != digest_b)
    failures += not check("length framing distinguishes field boundaries",
                          row_precondition_hash(("ab", "c")) != row_precondition_hash(("a", "bc")))
    values_moved = ("id", "name", "new/path.md", "new/path.md", values_a[4], "", "hash", "rev")
    failures += not check("byte precondition model detects stale row placement",
                          row_precondition_hash(values_moved) != digest_a)
    print("NOTE proposed Core row token carries an engine-computed byte hash; current schema token does not.")
    return failures


def row_put_with_token(db, token, new_header):
    """Model a Core row commit that checks the exact token after BEGIN IMMEDIATE."""
    db.execute("BEGIN IMMEDIATE")
    inside_transaction = db.in_transaction
    parts = token.split(".")
    if len(parts) != 7 or parts[:2] != ["pkt2", "t"]:
        db.rollback()
        return "bad-token", inside_transaction
    current = db.execute("SELECT token FROM pk_tokens WHERE id=?", (parts[3],)).fetchone()
    if current is None or current[0] != token:
        db.rollback()
        return "stale-token", inside_transaction
    row = db.execute(
        "SELECT id,name,path,path_key,header,body,hash,rev FROM records WHERE id=?",
        (parts[3],),
    ).fetchone()
    new_values = (row[0], row[1], row[2], row[3], new_header, row[5], row[6], row[7])
    new_byte_hash = row_precondition_hash(new_values)
    cursor = db.execute(
        "UPDATE records SET header=?,byte_hash=? "
        "WHERE id=? AND byte_hash=? AND rev=? AND path=?",
        (new_header, new_byte_hash, row[0], parts[6], parts[4], row[2]),
    )
    if cursor.rowcount != 1:
        db.rollback()
        return "stale-token", inside_transaction
    db.commit()
    return "applied", inside_transaction


def run_r12_token_probe():
    """Execute the proposed byte_hash Appendix B delta and exercise public/stale tokens."""
    failures = 0
    r12_sql = appendix_sql_with_byte_hash()
    uri = "file:pkf_r7_bytehash?mode=memory&cache=shared"
    engine = sqlite3.connect(uri, uri=True, isolation_level=None)
    engine.create_function("write_through_pk_inbox", 0, lambda: None)
    base_n = execute_statements(engine, r12_sql)
    execute_statements(engine, render_all_views({"measurement": ["title"]}))
    reader = sqlite3.connect(uri, uri=True, isolation_level=None)
    record_id = "pk_iiiiiiiiiiiiiiiiiiii"
    header_1 = '{"id":"pk_iiiiiiiiiiiiiiiiiiii","type":"measurement","title":"A"}'
    header_2 = '{ "id" : "pk_iiiiiiiiiiiiiiiiiiii", "type" : "measurement", "title" : "A" }'
    storage_values_1 = (record_id, "Measure", "Data/Measure.md", "data/measure.md",
                        header_1, "", "semantic-hash", "semantic-rev")
    byte_hash_1 = row_precondition_hash(storage_values_1)
    engine.execute("INSERT INTO pkf_meta(key,value) VALUES ('epoch','7')")
    engine.execute(
        "INSERT INTO records(id,name,path,path_key,header,body,hash,rev,byte_hash) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (*storage_values_1, byte_hash_1),
    )
    token_1 = reader.execute("SELECT token FROM pk_tokens WHERE id=?", (record_id,)).fetchone()[0]
    parts_1 = token_1.split(".")
    failures += not check("proposed Appendix B DDL adds guarded byte_hash and pkt2 token",
                          base_n > 25 and "byte_hash TEXT NOT NULL CHECK" in r12_sql
                          and "'pkt2.t.'" in r12_sql and len(parts_1) == 7
                          and parts_1[-1] == byte_hash_1, repr(token_1))
    failures += not check("unprivileged SQLite connection reads the row token",
                          token_1.startswith("pkt2.t.7."), token_1)
    try:
        reader.execute("UPDATE records SET byte_hash=? WHERE id=?", ("0" * 64, record_id))
        reader.commit()
        guard_result = False
    except sqlite3.OperationalError as exc:
        reader.rollback()
        guard_result = "write_through_pk_inbox" in str(exc)
    failures += not check("unprivileged write cannot change guarded byte_hash", guard_result)

    reader.execute(
        "INSERT INTO pk_inbox(op,request,principal) VALUES ('create','{}','external-tool')"
    )
    inbox_n = reader.execute("SELECT max(n) FROM pk_inbox").fetchone()[0]
    inbox_state = reader.execute("SELECT state FROM pk_inbox WHERE n=?", (inbox_n,)).fetchone()[0]
    failures += not check("unprivileged inbox submission remains allowed and pending",
                          inbox_state == "pending", inbox_state)
    try:
        reader.execute("UPDATE pk_inbox SET state='applied' WHERE n=?", (inbox_n,))
        reader.commit()
        inbox_update_blocked = False
    except sqlite3.OperationalError as exc:
        reader.rollback()
        inbox_update_blocked = "write_through_pk_inbox" in str(exc)
    try:
        reader.execute("DELETE FROM pk_inbox WHERE n=?", (inbox_n,))
        reader.commit()
        inbox_delete_blocked = False
    except sqlite3.OperationalError as exc:
        reader.rollback()
        inbox_delete_blocked = "write_through_pk_inbox" in str(exc)
    failures += not check("unprivileged inbox update guard remains intact", inbox_update_blocked)
    failures += not check("unprivileged inbox delete guard remains intact", inbox_delete_blocked)

    failures += not check("r12 byte-hash fixture changes only stored JSON bytes",
                          json.loads(header_1) == json.loads(header_2)
                          and header_1.encode("utf-8") != header_2.encode("utf-8"))
    applied, applied_in_transaction = row_put_with_token(engine, token_1, header_2)
    token_2 = reader.execute("SELECT token FROM pk_tokens WHERE id=?", (record_id,)).fetchone()[0]
    parts_2 = token_2.split(".")
    failures += not check("matching token commits inside SQLite transaction", applied == "applied"
                          and applied_in_transaction)
    failures += not check("byte-only drift stales token while semantic rev/path stay fixed",
                          parts_1[:-1] == parts_2[:-1] and parts_1[-1] != parts_2[-1]
                          and parts_2[-1] == row_precondition_hash(
                              (record_id, "Measure", "Data/Measure.md", "data/measure.md",
                               header_2, "", "semantic-hash", "semantic-rev")),
                          repr((parts_1[-2:], parts_2[-2:])))
    before_stale_attempt = engine.execute(
        "SELECT header,byte_hash,rev,path FROM records WHERE id=?", (record_id,)
    ).fetchone()
    stale_result, stale_in_transaction = row_put_with_token(engine, token_1, header_1)
    after_stale_attempt = engine.execute(
        "SELECT header,byte_hash,rev,path FROM records WHERE id=?", (record_id,)
    ).fetchone()
    failures += not check("stale token is refused inside SQLite transaction",
                          stale_result == "stale-token" and stale_in_transaction)
    failures += not check("stale refusal leaves row bytes unchanged",
                          before_stale_attempt == after_stale_attempt)
    failures += not check("unprivileged token reflects accepted row hash",
                          parts_2[-1] == after_stale_attempt[1])
    engine.close()
    reader.close()
    return failures


if __name__ == "__main__":
    view_failures, db = run_views_probe()
    storage_failures = run_storage_probe(db)
    row_precondition_failures = run_row_precondition_probe(db)
    r12_token_failures = run_r12_token_probe()
    failures = view_failures + storage_failures + row_precondition_failures + r12_token_failures
    print(f"ENV Python {platform.python_version()}; SQLite {sqlite3.sqlite_version}")
    print(f"RESULT {CHECK_COUNT - failures}/{CHECK_COUNT} checks passed; {failures} failed")
    raise SystemExit(1 if failures else 0)
