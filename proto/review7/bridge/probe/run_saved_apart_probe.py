#!/usr/bin/env python3 -B
"""Repeat host cursor cases with actual paragraph location assertions."""
import hashlib
import json
import sys
import threading
import time
import urllib.error
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path("/Users/tamas/Documents/Personal/Projects/plainkeep")
sys.path.insert(0, str(REPO / "proto/real/obsidian-mac"))
from cdp import Obs
from vault_cdp import ObsForVault
from bridge_client import BridgeClient
from run_host_probe import editor_state, reset_home, wait_bridge, wait_note


HOME_TEXT = "---\ntype: note\nid: pk_aaaaaaaaaaaaaaaaaaaa\ntitle: Home\n---\n\n# Home\n\nPara A line.\n\nPara B line.\n"


def cursor_at_line_end(o: ObsForVault, expected_line: str) -> dict:
    return o.js(r"""
      const e=window.__w2.A.view.editor;
      app.workspace.setActiveLeaf(window.__w2.A,{focus:true});
      const lines=e.getValue().split("\n");
      const line=lines.findIndex(value=>value===%s);
      if(line<0) return {ok:false,reason:"expected paragraph not found",line_count:lines.length,lines};
      e.setCursor({line,ch:lines[line].length});
      e.focus();
      const content=e.containerEl && e.containerEl.querySelector(".cm-content");
      if(content) content.focus();
      const cursor=e.getCursor();
      const active=document.activeElement;
      return {ok:cursor.line===line && e.getLine(cursor.line)===%s,cursor,line_text:e.getLine(cursor.line),expected_line:line,
        active_tag:active&&active.tagName,active_class:active&&String(active.className),active_is_content:active===content,
        active_contenteditable:active&&active.getAttribute("contenteditable")};
    """ % (json.dumps(expected_line), json.dumps(expected_line)))


def enter_marker(o: ObsForVault, marker: str, path="Home.md") -> dict:
    o.type(marker)
    after_keys = editor_state(o, path)
    if any(marker in (after_keys.get(key) or "") for key in ("disk", "editorA", "editorB")):
        return {"method": "dispatch-key-events", "state": after_keys}
    # Input.insertText is still delivered by CDP to Obsidian's focused editor.
    o.insert(marker)
    return {"method": "dispatch-key-events-then-insertText", "after_keys": after_keys, "state": editor_state(o, path)}


def after_save_case(o, client, target_line: str, marker: str) -> dict:
    source = client.read("Home.md")
    request = client.mutate_envelope(
        "Home.md", source["note"], source["owner"],
        "Para A line.", "Para A edited after save.", test_pause_after_save_ms=900,
    )
    cursor = cursor_at_line_end(o, target_line)
    result = {"cursor_assertion_before_save": cursor, "source_read": source["note"], "request": request}
    if not cursor.get("ok"):
        result["result"] = "held-before-request-cursor-assertion-failed"
        return result

    box = {"response": None, "error": None}

    def post():
        try:
            box["response"] = client.post("/mutate", request, timeout=12)
        except Exception as error:
            box["error"] = repr(error)

    thread = threading.Thread(target=post, daemon=True)
    thread.start()
    started = client.wait_for_event("save-started", request["request_id"])
    cursor_after_start = cursor_at_line_end(o, target_line)
    if not cursor_after_start.get("ok"):
        thread.join(timeout=15)
        result.update({
            "save_event": started,
            "cursor_assertion_after_save_started": cursor_after_start,
            "response": box["response"],
            "result": "held-after-save-cursor-assertion-failed",
        })
        return result
    input_result = enter_marker(o, marker)
    immediate = input_result["state"]
    thread.join(timeout=15)
    if thread.is_alive():
        result["result"] = "probe-thread-timeout"
        result["save_event"] = started
        result["immediate"] = immediate
        return result
    if box["error"]:
        result["result"] = "request-error"
        result["error"] = box["error"]
        result["save_event"] = started
        result["immediate"] = immediate
        return result

    time.sleep(2.8)
    settled = editor_state(o, "Home.md")
    expected_paragraph = target_line + marker
    result.update({
        "save_event": started,
        "cursor_assertion_after_save_started": cursor_after_start,
        "response": box["response"],
        "input": input_result,
        "immediate": immediate,
        "settled": settled,
        "expected_paragraph": expected_paragraph,
        "typing_stays_in_target_paragraph": all(expected_paragraph in (settled.get(key) or "") for key in ("disk", "editorA", "editorB")),
        "both_panes_and_disk_equal": settled["disk"] == settled["editorA"] == settled["editorB"],
        "result": "measured",
    })
    return result


def saved_apart_case(o, client, marker: str) -> dict:
    cursor = cursor_at_line_end(o, "Para B line.")
    result = {"cursor_assertion_before_typing": cursor}
    if not cursor.get("ok"):
        result["result"] = "held-before-typing-cursor-assertion-failed"
        return result
    input_result = enter_marker(o, marker)
    save_outcome = o.js("await Promise.all([window.__w2.A.view.save(),window.__w2.B.view.save()]); return 1")
    time.sleep(0.35)
    before = editor_state(o, "Home.md")
    expected_paragraph = "Para B line." + marker
    before_ok = all(expected_paragraph in (before.get(key) or "") for key in ("disk", "editorA", "editorB"))
    result["before_submission"] = {
        "state": before,
        "input": input_result,
        "view_save_outcome": save_outcome,
        "expected_paragraph": expected_paragraph,
        "marker_in_para_b_in_disk_and_both_panes": before_ok,
        "all_three_equal": before["disk"] == before["editorA"] == before["editorB"],
    }
    if not before_ok:
        result["result"] = "held-before-submission-marker-placement-assertion-failed"
        return result

    source = client.read("Home.md")
    response = client.post(
        "/mutate",
        client.mutate_envelope(
            "Home.md", source["note"], source["owner"],
            "Para A line.", "Para A edited with saved typing.",
        ),
    )
    time.sleep(0.4)
    after = editor_state(o, "Home.md")
    result.update({
        "source_read": source["note"],
        "response": response,
        "after_submission": after,
        "typing_stays_in_para_b": all(expected_paragraph in (after.get(key) or "") for key in ("disk", "editorA", "editorB")),
        "engine_edit_once": (after.get("disk") or "").count("Para A edited with saved typing.") == 1,
        "all_three_equal": after["disk"] == after["editorA"] == after["editorB"],
        "result": "measured",
    })
    return result


def stale_registration_after_unload(o, client, vault: Path) -> dict:
    source = client.read("Home.md")
    request = client.mutate_envelope(
        "Home.md", source["note"], source["owner"],
        "Para B line.", "STALE-REGISTRATION-WRITE",
    )
    note_path = vault / "Home.md"
    before = note_path.read_bytes()
    unload = o.js(r"""
      const id='pk-r12-host-probe';
      if(typeof app.plugins.disablePluginAndSave!=="function")
        return {supported:false,reason:"disablePluginAndSave-unavailable"};
      try {
        await app.plugins.disablePluginAndSave(id);
        return {supported:true,loaded:!!app.plugins.plugins[id],enabled:app.plugins.enabledPlugins.has(id),global:!!window.pkHostProbe};
      } catch(error) { return {supported:true,error:String(error)}; }
    """)
    time.sleep(0.25)
    unload_confirmed = unload.get("supported") and not unload.get("error") and not unload.get("loaded") and not unload.get("enabled") and not unload.get("global")
    transport = {"kind": "not-run", "reason": "plugin-unload-not-confirmed"}
    if unload_confirmed:
        transport = {"kind": "unexpected-response"}
        try:
            transport["response"] = client.post("/mutate", request, timeout=1.5)
            transport["kind"] = "http-response"
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            message = str(error)
            transport = {
                "kind": "connection-refused" if "connection refused" in message.lower() else "transport-error",
                "error_type": type(error).__name__,
                "error": message,
            }
    after = note_path.read_bytes()
    return {
        "bridge_was_loaded_before_unload": True,
        "disable_result": unload,
        "unload_confirmed": unload_confirmed,
        "request": request,
        "transport": transport,
        "before_sha256": hashlib.sha256(before).hexdigest(),
        "after_sha256": hashlib.sha256(after).hexdigest(),
        "no_engine_bytes_changed": before == after,
    }


def main():
    if len(sys.argv) != 5:
        raise SystemExit("usage: run_saved_apart_probe.py <vault-path> <listener-port> <cdp-port> <evidence-path>")
    vault = Path(sys.argv[1]).resolve()
    client = BridgeClient(int(sys.argv[2]))
    o = ObsForVault(int(sys.argv[3]), str(vault), timeout=60)
    evidence_path = Path(sys.argv[4]).resolve()
    health = wait_bridge(client)
    wait_note(client, "Home.md")
    out = {
        "app_version": o.js("return require('electron').ipcRenderer.sendSync('version')"),
        "owner": health["owner"],
        "fixture_id": "pk_aaaaaaaaaaaaaaaaaaaa",
        "cases": {},
    }
    try:
        reset_home(o, HOME_TEXT)
        out["cases"]["keypress_after_save_overlap_corrected"] = after_save_case(
            o, client, "Para A line.", " x-overlap-cursor-rerun"
        )
        reset_home(o, HOME_TEXT)
        out["cases"]["keypress_after_save_apart_corrected"] = after_save_case(
            o, client, "Para B line.", " y-apart-cursor-rerun"
        )
        reset_home(o, HOME_TEXT)
        out["cases"]["saved_apart_typing_corrected"] = saved_apart_case(
            o, client, " z-apart-saved-rerun"
        )
        out["cases"]["stale_registration_after_unload"] = stale_registration_after_unload(o, client, vault)
    finally:
        o.close()

    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"cases": {key: value.get("result", value.get("transport")) for key, value in out["cases"].items()}, "evidence": str(evidence_path)}, indent=2))


if __name__ == "__main__":
    main()
