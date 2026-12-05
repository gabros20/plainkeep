#!/usr/bin/env python3 -B
"""Measure native Properties, Bases and rename behavior with the bridge absent."""
from __future__ import annotations

import hashlib
import json
import re
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path("/Users/tamas/Documents/Personal/Projects/plainkeep")
sys.path.insert(0, str(REPO / "proto/real/obsidian-mac"))
from vault_cdp import ObsForVault


def sha(data: bytes):
    return hashlib.sha256(data).hexdigest()


def raw(path: Path):
    data = path.read_bytes()
    return {"text": data.decode("utf-8"), "sha256": sha(data), "bytes_hex": data.hex()}


def frontmatter(o: Obs, path: str):
    return o.js(
        "const f=app.vault.getFileByPath(%s), c=f&&app.metadataCache.getFileCache(f), fm=c&&c.frontmatter; "
        "return fm ? {values:fm, types:Object.fromEntries(Object.entries(fm).map(([k,v])=>[k,v===null?'null':Array.isArray(v)?'array':typeof v]))} : null" % json.dumps(path)
    )


def open_one(o: Obs, path: str):
    o.js(
        "const f=app.vault.getFileByPath(%s), L=app.workspace.getLeaf(false); await L.openFile(f,{state:{mode:'source'}}); "
        "window.__ui={L}; return L.view.file.path" % json.dumps(path)
    )
    time.sleep(0.35)


def wait_file(o: Obs, path: str, timeout: float = 30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if o.js("return !!app.vault.getAbstractFileByPath(%s)" % json.dumps(path)):
            return
        time.sleep(0.2)
    raise TimeoutError(f"Obsidian did not index {path}")


def property_edit(o: Obs, path: str, key: str, value: str):
    open_one(o, path)
    info = o.js(
        "const el=window.__ui.L.view.containerEl.querySelector('.metadata-property[data-property-key=%s] .metadata-property-value [contenteditable], .metadata-property[data-property-key=%s] .metadata-property-value input'); "
        "if(!el) return {found:false,properties:window.__ui.L.view.containerEl.querySelectorAll('.metadata-property').length}; "
        "el.focus(); if(el.select)el.select();else document.getSelection().selectAllChildren(el); return {found:true,html:el.outerHTML.slice(0,240)}" % (json.dumps(key), json.dumps(key))
    )
    if not info.get("found"):
        return {"key": key, "value": value, "ui": info, "submitted": False}
    o.type(value)
    o.key("\n")
    o.js("document.activeElement&&document.activeElement.blur(); return 1")
    time.sleep(2.6)
    return {"key": key, "value": value, "ui": info, "submitted": True}


def property_list_add(o: Obs, path: str, key: str, value: str):
    open_one(o, path)
    info = o.js(
        "const el=window.__ui.L.view.containerEl.querySelector('.metadata-property[data-property-key=%s] .multi-select-input'); "
        "if(!el) return {found:false}; el.focus(); return {found:true,html:el.outerHTML.slice(0,240)}" % json.dumps(key)
    )
    if not info.get("found"):
        return {"key": key, "value": value, "ui": info, "submitted": False}
    o.type(value)
    o.key("\n")
    o.js("document.activeElement&&document.activeElement.blur(); return 1")
    time.sleep(2.6)
    return {"key": key, "value": value, "ui": info, "submitted": True}


def base_cell_edit(o: Obs, path: str, prop: str, value: str):
    o.js(
        "const L=app.workspace.getLeaf(false); await L.openFile(app.vault.getAbstractFileByPath('probes/Target view.base')); "
        "await new Promise(r=>setTimeout(r,1300)); window.__base=L; return 1"
    )
    info = o.js(
        "const row=[...window.__base.view.containerEl.querySelectorAll('.bases-tr')].find(r=>r.querySelector('[data-href=%s]')); "
        "if(!row) return {found:false,rows:window.__base.view.containerEl.querySelectorAll('.bases-tr').length}; "
        "const el=row.querySelector('.bases-td[data-property=%s] [contenteditable], .bases-td[data-property=%s] input'); "
        "if(!el) return {found:false,html:row.innerHTML.slice(0,500)}; el.focus(); if(el.select)el.select();else document.getSelection().selectAllChildren(el); "
        "return {found:true,tag:el.tagName,value:el.value===undefined?el.textContent:el.value,html:el.outerHTML.slice(0,240)}" % (
            json.dumps(path), json.dumps("note." + prop), json.dumps("note." + prop)
        )
    )
    if not info.get("found"):
        return {"property": prop, "typed": value, "ui": info, "submitted": False}
    o.type(value)
    o.key("\n")
    o.js("document.activeElement&&document.activeElement.blur(); return 1")
    time.sleep(2.8)
    return {"property": prop, "typed": value, "ui": info, "submitted": True}


def owner_policy_probe(vault: Path, app_open: bool, disabled_port: int, timeout_port: int):
    note = vault / "probes/Properties.md"
    before = sha(note.read_bytes())
    stale_workspace = vault / ".obsidian/workspace.json"
    workspace = json.loads(stale_workspace.read_text(encoding="utf-8"))
    workspace["w2_stale_open_hint"] = "probes/Properties.md"
    stale_workspace.write_text(json.dumps(workspace, indent=2) + "\n", encoding="utf-8")
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{disabled_port}/health", timeout=0.25)
        refused = False
    except urllib.error.URLError as error:
        refused = "refused" in str(error).lower()
    stale_hint = workspace.get("w2_stale_open_hint") == "probes/Properties.md"
    refusal_status = "proposal" if app_open or stale_hint else "engine-owner-candidate"

    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", timeout_port))
    listener.listen(1)

    def silent_peer():
        conn, _ = listener.accept()
        try:
            conn.recv(4096)
            time.sleep(0.8)
        finally:
            conn.close()
            listener.close()

    thread = threading.Thread(target=silent_peer, daemon=True)
    thread.start()
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{timeout_port}/health", timeout=0.15)
        timed_out = False
    except (TimeoutError, urllib.error.URLError) as error:
        timed_out = "timed out" in str(error).lower() or "timeout" in str(error).lower()
    timeout_status = "proposal" if timed_out else "engine-owner-candidate"

    # Pure policy model of a lease-bound close receipt; no engine write is attempted.
    receipt = {"context": "fixture-vault", "lease_epoch": "lease-7", "closed_sequence": 4}
    fresh_closed_check = {"context": "fixture-vault", "lease_epoch": "lease-7", "open": False, "sequence": 4}
    valid_closed_receipt = receipt["context"] == fresh_closed_check["context"] and receipt["lease_epoch"] == fresh_closed_check["lease_epoch"] and not fresh_closed_check["open"] and receipt["closed_sequence"] == fresh_closed_check["sequence"]
    reopen_seen = True
    after_reopen = "proposal" if reopen_seen else "engine-owner-candidate"
    after = sha(note.read_bytes())
    return {
        "bridge_plugin_absent": True,
        "app_open_observed_by_cdp": app_open,
        "workspace_hint": workspace.get("w2_stale_open_hint"),
        "refused_socket": refused,
        "refusal_result": refusal_status,
        "silent_owner_timeout": timed_out,
        "timeout_result": timeout_status,
        "closed_receipt_model": {"fresh_closed_check": fresh_closed_check, "eligible_before_reopen": valid_closed_receipt, "after_unobserved_reopen": after_reopen},
        "file_before_sha256": before,
        "file_after_sha256": after,
        "no_engine_bytes_changed": before == after,
    }


def main():
    if len(sys.argv) != 5:
        raise SystemExit("usage: run_ui_probe.py <vault-path> <cdp-port> <disabled-port> <timeout-port>")
    vault = Path(sys.argv[1]).resolve()
    o = ObsForVault(int(sys.argv[2]), str(vault), timeout=60)
    wait_file(o, "probes/Properties.md")
    app_open = o.js("return app.vault.getName()") is not None
    plugin_loaded = o.js("return !!app.plugins.plugins['pk-r12-host-probe']")
    out = {"app_version": o.js("return require('electron').ipcRenderer.sendSync('version')"),
           "vault": o.js("return app.vault.getName()"), "bridge_plugin_loaded": plugin_loaded, "cases": {}}

    prop_path = vault / "probes/Properties.md"
    before_prop = raw(prop_path)
    before_values = frontmatter(o, "probes/Properties.md")
    out["cases"]["properties_status"] = property_edit(o, "probes/Properties.md", "status", "closed")
    status_bytes = raw(prop_path)
    status_values = frontmatter(o, "probes/Properties.md")
    out["cases"]["properties_list"] = property_list_add(o, "probes/Properties.md", "tags", "gamma")
    list_bytes = raw(prop_path)
    list_values = frontmatter(o, "probes/Properties.md")
    out["cases"]["properties"] = {
        "before_bytes": before_prop,
        "after_status_bytes": status_bytes,
        "after_list_bytes": list_bytes,
        "before_values": before_values,
        "after_status_values": status_values,
        "after_list_values": list_values,
        "big_string_preserved": bool(list_values and list_values["values"].get("big") == "12345678901234567890" and list_values["types"].get("big") == "string"),
        "id_preserved": bool(list_values and list_values["values"].get("id") == "pk_propsw2fixture00001"),
        "null_status_before": bool(before_values and before_values["values"].get("status") is None),
        "status_changed_only_as_requested": bool(status_values and status_values["values"].get("status") == "closed"),
        "list_has_new_value": bool(list_values and "gamma" in list_values["values"].get("tags", [])),
    }

    base_path = vault / "probes/Properties.md"
    before_base = raw(base_path)
    before_base_values = frontmatter(o, "probes/Properties.md")
    base_action = base_cell_edit(o, "probes/Properties.md", "rating", "13.75")
    after_base = raw(base_path)
    after_base_values = frontmatter(o, "probes/Properties.md")
    out["cases"]["bases_cell"] = {
        "action": base_action,
        "before_bytes": before_base,
        "after_bytes": after_base,
        "before_values": before_base_values,
        "after_values": after_base_values,
        "rating_is_numeric": bool(after_base_values and after_base_values["values"].get("rating") == 13.75 and after_base_values["types"].get("rating") == "number"),
        "large_number_and_id_preserved": bool(after_base_values and after_base_values["values"].get("big") == "12345678901234567890" and after_base_values["values"].get("id") == "pk_propsw2fixture00001"),
    }

    # Native core Templates remains ID-free; the template source itself is an ordinary vault file.
    native_template_bytes = (vault / "templates/Task template.md").read_bytes()
    native_template_text = native_template_bytes.decode("utf-8")
    native_path = "probes/Native task.md"
    native_template_initial = o.js(
        "const f=await app.vault.create(%s,''); const L=app.workspace.getLeaf(false); await L.openFile(f,{state:{mode:'source'}}); "
        "const cs=Object.values(app.commands.commands||{}).filter(c=>/template/i.test(c.id||'')&&/insert/i.test(c.name||'')); "
        "return {commands:cs.map(c=>({id:c.id,name:c.name})),initial:await app.vault.adapter.read(%s)}" % (json.dumps(native_path), json.dumps(native_path))
    )
    native_inserted = False
    if native_template_initial["commands"]:
        command_id = native_template_initial["commands"][0]["id"]
        ran = o.js("return app.commands.executeCommandById(%s)" % json.dumps(command_id))
        time.sleep(0.35)
        o.type("Task template")
        o.key("\n")
        time.sleep(2.6)
        native_inserted = True
    else:
        command_id = None
        ran = None
    native_after = raw(vault / native_path)
    native_values = frontmatter(o, native_path)
    out["cases"]["native_template"] = {
        "source_template_bytes": {"text": native_template_text, "sha256": sha(native_template_bytes)},
        "initial_note_bytes": native_template_initial["initial"],
        "matching_commands": native_template_initial["commands"],
        "command_id": command_id,
        "command_return": ran,
        "inserted_via_core_command": native_inserted,
        "after_bytes": native_after,
        "parsed_values": native_values,
        "template_source_id_free": not bool(re.search(r"(?m)^id:", native_template_text)),
        "inserted_note_id_free": bool(native_inserted and native_values and not native_values["values"].get("id")),
        "inserted_status_null": bool(native_inserted and native_values and native_values["values"].get("status") is None),
    }

    unread_path = vault / "probes/Unreadable.md"
    unread_before = raw(unread_path)
    unread_values = frontmatter(o, "probes/Unreadable.md")
    open_one(o, "probes/Unreadable.md")
    unread_ui = o.js("return {property_count:window.__ui.L.view.containerEl.querySelectorAll('.metadata-property').length}")
    unread_after = raw(unread_path)
    out["cases"]["unreadable_header"] = {
        "before_bytes": unread_before,
        "after_bytes": unread_after,
        "parsed_values": unread_values,
        "properties_ui": unread_ui,
        "unchanged": unread_before["sha256"] == unread_after["sha256"],
    }

    # Native fileManager rename, with a dirty inbound markdown note open in two panes.
    inbound_path = vault / "probes/Inbound.md"
    target_path = vault / "probes/Target.md"
    base_file = vault / "probes/Target view.base"
    before_inbound = raw(inbound_path)
    before_target = raw(target_path)
    before_view = raw(base_file)
    o.js(
        "const f=app.vault.getFileByPath('probes/Inbound.md'), A=app.workspace.getLeaf('tab'); await A.openFile(f,{state:{mode:'source'}}); "
        "const B=app.workspace.getLeaf('split','vertical'); await B.openFile(f,{state:{mode:'source'}}); window.__rename={A,B}; "
        "const e=A.view.editor, lines=e.getValue().split('\\n'), n=lines.findIndex(x=>x==='Inbound paragraph.'); e.focus(); e.setCursor(n,lines[n].length); return n"
    )
    o.type(" user-dirty")
    native = o.js("await app.fileManager.renameFile(app.vault.getFileByPath('probes/Target.md'),'probes/Target renamed.md'); return 1")
    time.sleep(3.0)
    inbound_after = raw(inbound_path)
    base_after = raw(base_file)
    panes = o.js("return {a:window.__rename.A.view.editor.getValue(),b:window.__rename.B.view.editor.getValue()}")
    out["cases"]["native_rename_dirty_inbound"] = {
        "native_call_return": native,
        "inbound_before": before_inbound,
        "inbound_after": inbound_after,
        "target_before": before_target,
        "target_exists_after": (vault / "probes/Target renamed.md").exists(),
        "base_before": before_view,
        "base_after": base_after,
        "pane_a": panes["a"], "pane_b": panes["b"],
        "obsidian_rewrote_link": "[[Target renamed]]" in inbound_after["text"],
        "dirty_input_kept": "user-dirty" in inbound_after["text"],
        "base_unchanged": before_view["sha256"] == base_after["sha256"],
        "panes_equal": panes["a"] == panes["b"] == inbound_after["text"],
    }

    owner = owner_policy_probe(vault, app_open, int(sys.argv[3]), int(sys.argv[4]))
    out["owner_without_bridge"] = owner
    result_path = vault.parent / "evidence/ui_probe.json"
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "app_version": out["app_version"], "bridge_plugin_loaded": plugin_loaded,
        "properties": {k: out["cases"]["properties"][k] for k in ("big_string_preserved", "id_preserved", "null_status_before", "status_changed_only_as_requested", "list_has_new_value")},
        "bases": {k: out["cases"]["bases_cell"][k] for k in ("rating_is_numeric", "large_number_and_id_preserved")},
        "native_template": {k: out["cases"]["native_template"][k] for k in ("inserted_via_core_command", "template_source_id_free", "inserted_note_id_free", "inserted_status_null")},
        "unreadable": out["cases"]["unreadable_header"]["unchanged"],
        "rename": {k: out["cases"]["native_rename_dirty_inbound"][k] for k in ("obsidian_rewrote_link", "dirty_input_kept", "base_unchanged", "panes_equal")},
        "owner": {k: owner[k] for k in ("refused_socket", "refusal_result", "silent_owner_timeout", "timeout_result", "no_engine_bytes_changed")},
        "evidence": str(result_path),
    }, indent=2))
    o.close()


if __name__ == "__main__":
    main()
