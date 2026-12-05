#!/usr/bin/env python3 -B
"""Drive the r12 bridge listener with W1 envelopes using real CDP keyboard input."""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import string
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path("/Users/tamas/Documents/Personal/Projects/plainkeep")
sys.path.insert(0, str(REPO / "proto/real/obsidian-mac"))
from bridge_client import BridgeClient
from vault_cdp import ObsForVault


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def wait_bridge(client: BridgeClient, timeout: float = 45):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            return client.get("/health")
        except OSError:
            time.sleep(0.25)
    raise TimeoutError("bridge listener did not start")


def wait_note(client: BridgeClient, path: str, timeout: float = 30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            return client.read(path)
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
        time.sleep(0.2)
    raise TimeoutError(f"host did not index fixture note {path}")


def editor_state(o: Obs, path: str):
    return o.js(
        "const p=%s, a=window.__w2 && window.__w2.A, b=window.__w2 && window.__w2.B; "
        "return {disk:await app.vault.adapter.read(p), editorA:a&&a.view.editor.getValue(), "
        "editorB:b&&b.view.editor.getValue(), id:(app.metadataCache.getFileCache(app.vault.getFileByPath(p))||{}).frontmatter?.id||null}" % json.dumps(path)
    )


def open_two(o: Obs, path: str):
    o.js(
        "const f=app.vault.getFileByPath(%s); "
        "const A=app.workspace.getLeaf('tab'); await A.openFile(f,{state:{mode:'source'}}); "
        "const B=app.workspace.getLeaf('split','vertical'); await B.openFile(f,{state:{mode:'source'}}); "
        "window.__w2={A,B}; return {a:A.view.file.path,b:B.view.file.path}" % json.dumps(path)
    )


def close_two(o: Obs):
    o.js("if(window.__w2){window.__w2.A.detach();window.__w2.B.detach();delete window.__w2;} return 1")


def reset_home(o: Obs, text: str):
    close_two(o)
    o.js(
        "const f=app.vault.getFileByPath('Home.md'); await app.vault.modify(f,%s); return 1" % json.dumps(text)
    )
    time.sleep(0.35)
    open_two(o, "Home.md")
    time.sleep(0.35)


def async_post(client: BridgeClient, body: dict, route: str = "/mutate"):
    box = {"response": None, "error": None}

    def run():
        try:
            box["response"] = client.post(route, body, timeout=12)
        except Exception as error:  # captured for the main test thread
            box["error"] = repr(error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread, box


def type_after_save(o: Obs, client: BridgeClient, path: str, line: int, ch: int, text: str, replace: str):
    read = client.read(path)
    note = read["note"]
    owner = read["owner"]
    body = client.mutate_envelope(path, note, owner, "Para A line.", replace, test_pause_after_save_ms=900)
    o.js(
        "const e=window.__w2.A.view.editor; app.workspace.setActiveLeaf(window.__w2.A,{focus:true}); "
        "e.focus(); e.setCursor(%d,%d); return 1" % (line, ch)
    )
    thread, box = async_post(client, body)
    started = client.wait_for_event("save-started", body["request_id"])
    o.type(text)
    thread.join(timeout=15)
    if box["error"]:
        raise RuntimeError(box["error"])
    immediate = editor_state(o, path)
    time.sleep(2.8)
    settled = editor_state(o, path)
    return {
        "request_id": body["request_id"],
        "save_event": started,
        "response": box["response"],
        "immediate": immediate,
        "settled": settled,
        "typing_kept_in_expected_paragraph": text.strip() in (settled["editorA"] or ""),
        "both_panes_equal_after_autosave": settled["editorA"] == settled["editorB"] == settled["disk"],
    }


def render_initial(template: str, title: str, rid: str):
    rendered = template.replace("{{title}}", title)
    rendered, status_count = re.subn(r"(?m)^status:\s*$", "status: inbox", rendered, count=1)
    if status_count != 1:
        raise ValueError("template did not have one empty status key")
    if re.search(r"(?m)^id:", rendered):
        raise ValueError("source template must be ID-free")
    rendered, type_count = re.subn(r"(?m)^type: task\s*$", f"type: task\nid: {rid}", rendered, count=1)
    if type_count != 1:
        raise ValueError("template did not have type: task")
    return rendered


def main():
    if len(sys.argv) != 4:
        raise SystemExit("usage: run_host_probe.py <vault-path> <listener-port> <cdp-port>")
    vault = Path(sys.argv[1]).resolve()
    client = BridgeClient(int(sys.argv[2]))
    o = ObsForVault(int(sys.argv[3]), str(vault), timeout=60)
    health = wait_bridge(client)
    wait_note(client, "Home.md")
    out = {"app_version": o.js("return require('electron').ipcRenderer.sendSync('version')"),
           "plugin": o.js("return app.plugins.plugins['pk-r12-host-probe']?.manifest.version"),
           "owner": health["owner"], "cases": {}}

    # Plainkeep template renderer and CLI create: ID + first status in the complete payload.
    template_path = vault / "templates/Task template.md"
    template_bytes = template_path.read_bytes()
    template = template_bytes.decode("utf-8")
    rid = "pk_" + "".join(secrets.choice(string.ascii_lowercase + "234567") for _ in range(20))
    initial = render_initial(template, "W2 CLI first write", rid)
    create_before = client.get("/write-events")["events"]
    create_body = client.create_envelope("Tasks/W2 CLI first write.md", rid, initial, health["owner"], hashlib.sha256(template_bytes).hexdigest())
    created = client.post("/create", create_body)
    create_after = client.get("/write-events")["events"]
    new_events = create_after[len(create_before):]
    out["cases"]["create_template_payload"] = {
        "request": create_body,
        "response": created,
        "first_write_has_id": bool(re.search(r"(?m)^id:\s*" + re.escape(rid) + r"$", created.get("first_write", {}).get("text", ""))),
        "first_write_has_first_status": bool(re.search(r"(?m)^status:\s*inbox$", created.get("first_write", {}).get("text", ""))),
        "source_template_has_no_id": not bool(re.search(r"(?m)^id:", template)),
        "first_create_events": new_events,
        "exactly_one_create_no_modify": sum(e["kind"] == "create" and e["path"] == create_body["target"]["path"] for e in new_events) == 1 and not any(e["kind"] == "modify" and e["path"] == create_body["target"]["path"] for e in new_events),
    }

    home_text = "---\ntype: note\nid: pk_homew2fixture000001\ntitle: Home\n---\n\n# Home\n\nPara A line.\n\nPara B line.\n"
    reset_home(o, home_text)

    # Valid, single edit on the exact source bytes while both panes show the same note.
    source = client.read("Home.md")
    valid_body = client.mutate_envelope("Home.md", source["note"], source["owner"], "Para A line.", "Para A edited once.")
    valid = client.post("/mutate", valid_body)
    time.sleep(0.4)
    valid_state = editor_state(o, "Home.md")
    out["cases"]["valid_two_pane_edit"] = {
        "response": valid,
        "disk": valid_state["disk"],
        "editorA": valid_state["editorA"],
        "editorB": valid_state["editorB"],
        "applied_once": (valid_state["disk"] or "").count("Para A edited once.") == 1,
        "both_panes_and_disk_equal": valid_state["disk"] == valid_state["editorA"] == valid_state["editorB"],
    }

    # Real keypress after save() has started: both overlapping and other-paragraph requests must hold.
    reset_home(o, home_text)
    out["cases"]["keypress_after_save_overlap"] = type_after_save(o, client, "Home.md", 2, 6, " x-overlap-after-save", "Para A edited.")
    reset_home(o, home_text)
    out["cases"]["keypress_after_save_apart"] = type_after_save(o, client, "Home.md", 4, 12, " y-apart-after-save", "Para A edited.")

    # Typing in another paragraph already persisted before the CLI read is part of the exact precondition.
    reset_home(o, home_text)
    o.js("const e=window.__w2.A.view.editor; app.workspace.setActiveLeaf(window.__w2.A,{focus:true}); e.focus(); e.setCursor(4,12); return 1")
    o.type(" z-apart-saved")
    time.sleep(2.5)
    saved_source = client.read("Home.md")
    saved_apart = client.post("/mutate", client.mutate_envelope("Home.md", saved_source["note"], saved_source["owner"], "Para A line.", "Para A edited with saved typing."))
    time.sleep(0.35)
    saved_state = editor_state(o, "Home.md")
    out["cases"]["saved_apart_typing"] = {
        "response": saved_apart,
        "state": saved_state,
        "typing_stays_in_paragraph": "Para B line. z-apart-saved" in (saved_state["disk"] or ""),
        "edit_applied_once": (saved_state["disk"] or "").count("Para A edited with saved typing.") == 1,
    }

    # A wrong id with correct bytes/path is not authorized by the path alone.
    current = client.read("Home.md")
    wrong_id_body = client.mutate_envelope("Home.md", current["note"], current["owner"], "Para A edited with saved typing.", "WRONG-ID-WRITE")
    wrong_id_body["target"]["id"] = "pk_wrongtargetw2fixture01"
    before_wrong = current["note"]["byte_sha256"]
    wrong_id = client.post("/mutate", wrong_id_body)
    after_wrong = client.read("Home.md")["note"]["byte_sha256"]
    out["cases"]["target_id_recheck"] = {"response": wrong_id, "before_sha256": before_wrong, "after_sha256": after_wrong, "no_bytes_changed": before_wrong == after_wrong}

    # Same path and bytes, new TFile object: old instance evidence must hold the request.
    close_two(o)
    reused = client.read("Reused.md")
    replacement = o.js(r"""
      const path='Reused.md', old=app.vault.getFileByPath(path), bytes=await app.vault.read(old);
      await app.vault.delete(old,true); const fresh=await app.vault.create(path,bytes);
      return {path:fresh.path,text:await app.vault.read(fresh),same_object:old===fresh};
    """)
    reuse_body = client.mutate_envelope("Reused.md", reused["note"], reused["owner"], "Keep this content.", "Changed after path reuse.")
    reuse_result = client.post("/mutate", reuse_body)
    out["cases"]["same_bytes_path_reuse"] = {
        "old_sha256": reused["note"]["byte_sha256"],
        "replacement_sha256": digest(replacement["text"]),
        "replacement_same_object": replacement["same_object"],
        "response": reuse_result,
        "no_write": (await_note := client.read("Reused.md")["note"]["byte_sha256"]) == reused["note"]["byte_sha256"],
        "observed_after_hash": await_note,
    }

    # Native Obsidian rename while an inbound note is dirty in two panes.
    close_two(o)
    open_two(o, "Inbound.md")
    o.js("const e=window.__w2.A.view.editor; app.workspace.setActiveLeaf(window.__w2.A,{focus:true}); e.focus(); e.setCursor(4,17); return 1")
    o.type(" user-dirty")
    before_inbound = o.js("return app.vault.adapter.read('Inbound.md')")
    before_base = (vault / "Target view.base").read_text(encoding="utf-8")
    inbound_before_rename = client.read("Inbound.md")
    competing_body = client.mutate_envelope(
        "Inbound.md", inbound_before_rename["note"], inbound_before_rename["owner"],
        "Inbound paragraph.", "Engine paragraph must not race rename."
    )
    rename_request_id = str(uuid.uuid4())
    rename_thread, rename_box = async_post(
        client,
        {"request_id": rename_request_id, "from": "Target.md", "to": "Target renamed.md", "test_hold_ms": 900},
        route="/native-rename",
    )
    rename_observed = client.wait_for_event("rename-observed", rename_request_id)
    competing_result = client.post("/mutate", competing_body)
    rename_thread.join(timeout=15)
    if rename_box["error"]:
        raise RuntimeError(rename_box["error"])
    native_rename = rename_box["response"]
    time.sleep(3.0)
    inbound_state = editor_state(o, "Inbound.md")
    after_base = (vault / "Target view.base").read_text(encoding="utf-8")
    resolved = o.js("return app.metadataCache.resolvedLinks['Inbound.md'] || {}")
    out["cases"]["native_rename_dirty_inbound"] = {
        "response": native_rename,
        "rename_observed": rename_observed,
        "competing_request": competing_body,
        "competing_response": competing_result,
        "inbound_before": before_inbound,
        "inbound_after": inbound_state,
        "base_before": before_base,
        "base_after": after_base,
        "resolved_links": resolved,
        "link_rewritten_by_obsidian": "[[Target renamed]]" in (inbound_state["disk"] or ""),
        "typed_text_preserved": "user-dirty" in (inbound_state["disk"] or ""),
        "base_reference_untouched": before_base == after_base,
        "competing_engine_edit_held": competing_result.get("status") == "proposal" and competing_result.get("reason") == "native-rename-in-progress",
        "competing_edit_not_present": "Engine paragraph must not race rename." not in (inbound_state["disk"] or ""),
        "panes_equal": inbound_state["disk"] == inbound_state["editorA"] == inbound_state["editorB"],
    }

    result_path = vault.parent / "evidence/host_probe.json"
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "app_version": out["app_version"], "plugin": out["plugin"],
        "create": {k: out["cases"]["create_template_payload"][k] for k in ("first_write_has_id", "first_write_has_first_status", "exactly_one_create_no_modify")},
        "valid": {k: out["cases"]["valid_two_pane_edit"][k] for k in ("applied_once", "both_panes_and_disk_equal")},
        "after_save_overlap": out["cases"]["keypress_after_save_overlap"]["response"],
        "after_save_apart": out["cases"]["keypress_after_save_apart"]["response"],
        "same_bytes_path_reuse": out["cases"]["same_bytes_path_reuse"],
        "native_rename": {k: out["cases"]["native_rename_dirty_inbound"][k] for k in ("link_rewritten_by_obsidian", "typed_text_preserved", "base_reference_untouched", "competing_engine_edit_held", "competing_edit_not_present", "panes_equal")},
        "evidence": str(result_path),
    }, indent=2))
    o.close()


if __name__ == "__main__":
    main()
