#!/usr/bin/env python3 -B
"""Condense results/<version>/*.json into results/summary.json (the numbers RESULTS.txt quotes)."""
import json
from pathlib import Path

R = Path(__file__).resolve().parent / "results"


def load(v, n):
    p = R / v / f"{n}.json"
    return json.loads(p.read_text()) if p.exists() else None


def t1(v):
    out = {}
    for n in ("t1_dirty", "t1_dirty_flushed"):
        d = load(v, n)
        if not d:
            continue
        for k, s in d["summary"].items():
            out[k] = s
        seen = {}
        for t in d["trials"]:
            if t.get("process_saw_typed") is not None:
                key = f'{t["kind"]}@{t["delay_ms"]}'
                seen.setdefault(key, [0, 0])
                seen[key][0] += bool(t["process_saw_typed"])
                seen[key][1] += 1
        out.setdefault("_process_saw_unsaved_text", {}).update({k: f"{a}/{b}" for k, (a, b) in seen.items()})
        garbled = [t["status_line_disk"] and t["disk"].split("\n")[-2] for t in d["trials"] if t["kind"] == "process_conflict" and t["op_result"] == "applied"]
        if garbled:
            out["_process_conflict_merged_lines"] = sorted(set(garbled))
    return out


def t2(v):
    d = load(v, "t2_rename")
    rows = []
    for r in d["runs"]:
        rep = r["report"] or {}
        ch = r["disk_changes"]
        rows.append({"i": r["i"], "how": r["how"], "links_updated_ms": rep.get("settle", {}).get("links_updated_ms"),
                     "settled_ms": rep.get("settle", {}).get("settled_ms"), "double_rewrite_flag": rep.get("double_rewrite"),
                     "obsidian_rewrote_during_pk_rename": rep.get("obsidian_rewrote"),
                     "writes_per_source": {k.split("/")[-1]: x["writes"] for k, x in rep.get("verify", {}).items()},
                     "all_sources_verified": all(x["links_new"] and not x["links_old"] for x in rep.get("verify", {}).values()),
                     "base_rewritten": any(k.endswith(".base") for k in ch),
                     "canvas_rewritten": any(k.endswith(".canvas") for k in ch),
                     "excalidraw_rewritten": any(k.endswith(".excalidraw.md") for k in ch),
                     "big_number_corrupted_in": [k.split("/")[-1] for k, c in ch.items() if isinstance(c, list) and any("coerced:big" in x for x in c)],
                     "proposal": sorted({(p["path"].split("/")[-1], p["kind"]) for p in rep.get("proposal", []) if p["path"].startswith(r["from"].rsplit("/", 1)[0])})})
    return rows


def t3(v):
    d = load(v, "t3_writers")
    out = {}
    for x in d:
        if "classes" in x:
            out[x["case"]] = {"kit": x["classes"], "plugin": [e.get("classes") for e in x["pk_events"] if e["kind"] == "modify"],
                              "diagnostic": any(e["kind"] == "diagnostic" for e in x["pk_events"])}
        elif x["case"] == "templater-new-notes":
            out[x["case"]] = {"ids": x["ids"], "enrolled": len(x["enrolled"]), "template_id": x["template_id"]}
        else:
            out[x["case"]] = {k: x[k] for k in x if k != "case"}
    return out


def t4(v):
    d = load(v, "t4_canvas_excalidraw")
    return {"canvas": [{k: s[k] for k in s if k not in ("before", "after")} for s in d["canvas"]],
            "excalidraw": [{k: x[k] for k in ("i", "how", "compressed", "text_elements_has_new", "scene_has_new", "err")} for x in d["excalidraw"]]}


def t5(v):
    return [{k: s[k] for k in ("step", "loaded", "handlers", "interval_ticks_1200ms", "worker_msgs_1200ms", "style_elements", "body_class", "commands", "proposals", "drafts", "plugin_dir")} for s in load(v, "t5_lifecycle")]


def t6(v):
    d = load(v, "t6_hide_exclude")
    st = {k: {kk: d[k][kk] for kk in ("explorer_open", "folder_displayed", "style_elements", "filters")} for k in d if isinstance(d[k], dict) and "filters" in d[k]}
    app_json_changed_by_hide = d["initial"]["app_json"] != d["after_hide"]["app_json"] or d["initial"]["app_json"] != d["after_reveal"]["app_json"]
    pb, pe = d["probe_before"], d["probe_excluded"]
    eff = {"search": [pb["search_sys"], pe["search_sys"]], "graph_plainkeep_nodes": [pb["graph_has_plainkeep"], pe["graph_has_plainkeep"]],
           "switcher_note": [pb["switcher_note"], pe["switcher_note"]], "switcher_vault": [pb["switcher_vault"], pe["switcher_vault"]],
           "link_suggestions": [d["suggest_before"], d["suggest_excluded"]], "resolved_links": [pb["resolved_probe"], pe["resolved_probe"]],
           "backlinks": [pb["backlinks_vault"], pe["backlinks_vault"]], "isUserIgnored": [pb["isUserIgnored"], pe["isUserIgnored"]]}
    return {"states": st, "app_json_changed_by_hide_or_reveal": app_json_changed_by_hide, "excluded_effects_before_after": eff,
            "restored_equals_before": {k: d["probe_restored"][k] == pb[k] for k in pb}}


def t7(v):
    d = load(v, "t7_links")
    return {"summary": d["summary"], "differences": [f'{r["verdict"]}: {r["source"]} {r["kind"]} {r["text"]!r} -> obsidian {r["obsidian_dest"]} / pkf {r["pkf"]["status"]} {r["pkf"]["target"] or r["pkf"]["candidates"] or r["pkf"]["reason"]}'
                                                     for r in d["rows"] if not r["verdict"].startswith("agree")]}


def main():
    out = {}
    for v in sorted(p.name for p in R.iterdir() if p.is_dir()):
        out[v] = {"version": load(v, "t8_version")}
        for f in (t1, t2, t3, t4, t5, t6, t7):
            try:
                out[v][f.__name__] = f(v)
            except Exception as e:  # noqa: BLE001
                out[v][f.__name__] = f"ERROR {e!r}"
    (R / "summary.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=list))
    print(json.dumps(out, indent=1, ensure_ascii=False, default=list)[:200])


if __name__ == "__main__":
    main()
