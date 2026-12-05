#!/usr/bin/env python3
"""Create disposable, isolated Obsidian fixtures for the W2 bridge probe.

Run with Python 3 and PYTHONDONTWRITEBYTECODE=1. The script refuses an existing
run directory; it never removes or edits a prior fixture.
"""
import json
import shutil
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path


REPO = Path("/Users/tamas/Documents/Personal/Projects/plainkeep")
BRIDGE = REPO / "proto/review7/bridge"
PLUGIN = BRIDGE / "probe/plugin"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")


def profile(path: Path, vault: Path, vault_id: str) -> None:
    path.mkdir(parents=True, exist_ok=False)
    data = {
        "vaults": {vault_id: {"path": str(vault), "ts": int(time.time() * 1000), "open": True}},
        "updateDisabled": True,
        "safeMode": False,
    }
    write(path / "obsidian.json", json.dumps(data, indent=2) + "\n")


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def obsidian_config(vault: Path, plugin: bool, port: int | None = None) -> None:
    ob = vault / ".obsidian"
    (ob / "plugins").mkdir(parents=True, exist_ok=True)
    write(ob / "app.json", json.dumps({
        "alwaysUpdateLinks": True,
        "newLinkFormat": "shortest",
        "useMarkdownLinks": False,
        "promptDelete": False,
    }, indent=2) + "\n")
    write(ob / "core-plugins.json", json.dumps(["file-explorer", "properties", "bases", "templates"], indent=2) + "\n")
    write(ob / "community-plugins.json", json.dumps(["pk-r12-host-probe"] if plugin else [], indent=2) + "\n")
    write(ob / "templates.json", json.dumps({"folder": "templates"}, indent=2) + "\n")
    if plugin:
        dest = ob / "plugins/pk-r12-host-probe"
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PLUGIN / "main.js", dest / "main.js")
        shutil.copy2(PLUGIN / "manifest.json", dest / "manifest.json")
        write(dest / "data.json", json.dumps({"port": port}, indent=2) + "\n")


def record(path: Path, rid: str, body: str, extra: str = "") -> None:
    write(path, f"---\ntype: note\nid: {rid}\ntitle: {path.stem}\n{extra}---\n\n{body.rstrip()}\n")


def make_host_vault(root: Path, listener_port: int) -> None:
    root.mkdir(parents=True, exist_ok=False)
    obsidian_config(root, True, listener_port)
    (root / "templates").mkdir()
    (root / "Tasks").mkdir()
    write(root / "templates/Task template.md", "---\ntype: task\nstatus:\ntags: []\n---\n\n# {{title}}\n\n## Notes\n")
    write(root / "plainkeep/types/task.type.md", "---\ntype: type\nname: task\nfolder: Tasks\ntemplate: [[Task template]]\nids: required\nstatuses:\n  - inbox\n  - open\n  - done\n---\n")
    record(root / "Home.md", "pk_homew2fixture000001", "# Home\n\nPara A line.\n\nPara B line.")
    record(root / "Reused.md", "pk_reusedw2fixture0001", "# Reused\n\nKeep this content.")
    record(root / "Target.md", "pk_targetw2fixture00001", "# Target\n")
    record(root / "Inbound.md", "pk_inboundw2fixture001", "# Inbound\n\nSee [[Target]].\n\nInbound paragraph.")
    write(root / "Target view.base", "filters:\n  or:\n    - file.name == \"Target\"\n    - file.hasLink(link(\"Target\"))\nviews:\n  - type: table\n    name: Target refs\n")


def make_ui_vault(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=False)
    obsidian_config(root, False)
    (root / "probes").mkdir()
    (root / "templates").mkdir()
    write(root / "templates/Task template.md", "---\ntype: task\nstatus:\ntags: []\n---\n\n# {{title}}\n\n## Notes\n")
    write(root / "probes/Properties.md", "---\ntype: note\nid: pk_propsw2fixture00001\ntitle: Property probe\nstatus:\nbig: \"12345678901234567890\"\nrating: 12.50\ntags: [alpha, beta]\n---\n\n# Property probe\n\nOrdinary Properties and Bases edits.\n")
    write(root / "probes/Unreadable.md", "---\ntype: note\nid: pk_unreadw2fixture0001\nstatus: open\nstatus: waiting\nbig: \"12345678901234567890\"\n---\n\n# Unreadable\n")
    record(root / "probes/Target.md", "pk_targetuiw2fixture00001", "# Target\n")
    record(root / "probes/Inbound.md", "pk_inbounduiw2fixture001", "# Inbound\n\nSee [[Target]].\n\nInbound paragraph.")
    write(root / "probes/Target view.base", "filters:\n  and:\n    - file.inFolder(\"probes\")\nviews:\n  - type: table\n    name: Host cells\n    order:\n      - file.name\n      - status\n      - rating\n      - tags\n")
    write(root / ".obsidian/workspace.json", json.dumps({
        "lastOpenFiles": ["probes/Properties.md"],
        "activeFile": "probes/Properties.md",
        "savedBy": "W2 stale workspace fixture",
    }, indent=2) + "\n")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: make_fixtures.py <new-run-directory>")
    run = Path(sys.argv[1]).expanduser().resolve()
    run.mkdir(parents=True, exist_ok=False)
    ports = {
        "baseline_cdp": free_port(),
        "host_cdp": free_port(),
        "ui_cdp": free_port(),
        "host_listener": free_port(),
        "disabled_listener": free_port(),
        "timeout_listener": free_port(),
    }
    write(run / "ports.json", json.dumps(ports, indent=2) + "\n")

    baseline_vault = run / "baseline/vault"
    baseline_profile = run / "baseline/userdata"
    baseline_vault.parent.mkdir(parents=True)
    subprocess.run(["sh", str(REPO / "proto/review6/bridge/setup_vault.sh"), str(baseline_vault)], check=True)
    write(baseline_vault / "Home.md", "# Home\n\nPara A line.\n\nPara B line.\n\nPlan: [[Kitchen plan]]\n")
    profile(baseline_profile, baseline_vault, uuid.uuid4().hex[:16])

    host_vault = run / "host/vault"
    make_host_vault(host_vault, ports["host_listener"])
    profile(run / "host/userdata", host_vault, uuid.uuid4().hex[:16])

    ui_vault = run / "ui/vault"
    make_ui_vault(ui_vault)
    profile(run / "ui/userdata", ui_vault, uuid.uuid4().hex[:16])
    print(json.dumps({"run": str(run), "ports": ports}, indent=2))


if __name__ == "__main__":
    main()
