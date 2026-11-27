"""Case 2: what Obsidian's processFrontMatter does to a PKF header, and what our codec makes of the result."""
import json
import shutil
import sys
import time
from pathlib import Path

import drive

sys.path.insert(0, str(drive.HERE.parent / "kernel"))
import codec  # noqa: E402

R = drive.VAULT / "records"
COPIES = {
    "x-header-noop": "rec-header", "x-header-set": "rec-header", "x-header-add": "rec-header",
    "x-canon-noop": "rec-canon", "x-canon-set": "rec-canon", "x-canon-add": "rec-canon",
}
JS = r"""
const pf = async (name, fn) => { const f = app.vault.getAbstractFileByPath(`records/${name}.md`); await app.fileManager.processFrontMatter(f, fn); };
await pf('x-header-noop', fm => {});
await pf('x-canon-noop', fm => {});
await pf('x-header-set', fm => { fm.flag = false; });
await pf('x-canon-set', fm => { fm.flag = false; });
await pf('x-header-add', fm => { fm.extra = 'added'; });
await pf('x-canon-add', fm => { fm.extra = 'added'; });
return 'done';
"""


def analyze(b, a):
    """Compare two byte strings of one record: strict-codec verdicts, hash, value changes."""
    entry = {"bytes_changed": a != b}
    hb = ha = None
    try:
        hb, bb = codec.parse(b)
        entry["before_hash"] = codec.content_hash(hb, bb)
    except codec.CodecError as e:
        entry["before_parse_error"] = str(e)
    try:
        ha, ba = codec.parse(a)
        entry["after_hash"] = codec.content_hash(ha, ba)
        entry["strict_parse"] = "accepted"
        entry["hash_equal"] = entry.get("before_hash") == entry["after_hash"]
        if hb is not None:
            entry["value_changes"] = {k: [hb.get(k), ha.get(k)] for k in sorted(set(hb) | set(ha)) if hb.get(k) != ha.get(k)}
            entry["body_equal"] = bb == ba
            entry["hash_equal_ignoring_n"] = codec.content_hash({k: v for k, v in hb.items() if k != "n"}, bb) == codec.content_hash({k: v for k, v in ha.items() if k != "n"}, ba)
            entry["title_codepoints_preserved"] = hb.get("title") == ha.get("title")
            entry["recanonicalised_equals_before"] = codec.canonical(ha, ba).encode() == b
            entry["recanonicalised_after_equals_canonical_before"] = codec.canonical(ha, ba) == codec.canonical(hb, bb)
    except codec.CodecError as e:
        entry["strict_parse"] = f"REJECTED: {e}"
    return entry


def run():
    for new, old in COPIES.items():
        shutil.copy(R / f"{old}.md", R / f"{new}.md")
    time.sleep(3)
    res = drive.case("case2-processFrontMatter", JS)
    d = drive.RESULTS / "case2-processFrontMatter"
    report = {}
    for new in COPIES:
        b = (d / "before" / "records" / f"{new}.md").read_bytes()
        a = (d / "after" / "records" / f"{new}.md").read_bytes()
        entry = analyze(b, a)
        report[new] = entry
    (drive.RESULTS / "case2-analysis.json").write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str))
    return res, report


if __name__ == "__main__":
    res, rep = run()
    print(res)
    print((drive.RESULTS / "case2-processFrontMatter" / "diff.txt").read_text())
    print(json.dumps(rep, indent=1, ensure_ascii=False, default=str))
