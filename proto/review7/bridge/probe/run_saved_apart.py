#!/usr/bin/env python3 -B
"""Launch a fresh isolated Obsidian profile for only the saved-apart rerun."""
import json
import os
import socket
import subprocess
import sys
import uuid
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path("/Users/tamas/Documents/Personal/Projects/plainkeep")
BRIDGE = REPO / "proto/review7/bridge"
PROBE = BRIDGE / "probe"
sys.path.insert(0, str(PROBE))
from make_fixtures import profile
from run_round import launch_and_run


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: run_saved_apart.py <existing-completed-run-directory>")
    run_dir = Path(sys.argv[1]).expanduser().resolve()
    ports = json.loads((run_dir / "ports.json").read_text(encoding="utf-8"))
    vault = run_dir / "host/vault"
    evidence = run_dir / "host/evidence/cursor_rerun_corrected.json"
    if not (run_dir / "baseline/evidence/repro_v11.json").exists():
        raise SystemExit("targeted rerun requires the completed baseline evidence")
    if not (run_dir / "host/evidence/host_probe.json").exists():
        raise SystemExit("targeted rerun requires the original host evidence")
    if evidence.exists():
        raise SystemExit(f"refusing to overwrite prior targeted evidence: {evidence}")

    profile_dir = run_dir / "host-cursor-rerun-corrected/userdata"
    profile_dir.parent.mkdir(parents=True, exist_ok=False)
    profile(profile_dir, vault, uuid.uuid4().hex[:16])
    cdp_port = free_port()
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    command = [
        sys.executable, "-B", str(PROBE / "run_saved_apart_probe.py"),
        str(vault), str(ports["host_listener"]), str(cdp_port), str(evidence),
    ]
    launch_and_run(
        run_dir, "host-cursor-rerun-corrected", profile_dir, cdp_port, vault, command,
        plugin_id="pk-r12-host-probe",
    )
    print(json.dumps({"evidence": str(evidence), "profile": str(profile_dir), "cdp_port": cdp_port}, indent=2))


if __name__ == "__main__":
    main()
