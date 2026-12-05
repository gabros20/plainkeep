#!/usr/bin/env python3 -B
"""Run all W2 real-host probes in fresh Obsidian profiles and disposable vaults."""
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path("/Users/tamas/Documents/Personal/Projects/plainkeep")
BRIDGE = REPO / "proto/review7/bridge"
PROBE = BRIDGE / "probe"
sys.path.insert(0, str(REPO / "proto/real/obsidian-mac"))
from cdp import Obs
from vault_cdp import ObsForVault


def stop(proc: subprocess.Popen, port: int) -> None:
    if proc.poll() is not None:
        return
    try:
        obs = Obs(port, timeout=2)
        obs.close()
    except Exception:
        pass
    proc.terminate()
    try:
        proc.wait(timeout=12)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def enable_fixture_plugin(cdp_port: int, vault: Path, plugin_id: str) -> dict:
    obs = ObsForVault(cdp_port, str(vault), timeout=60)
    result = obs.js(
        "if(app.plugins.setEnable)await app.plugins.setEnable(true); "
        "if(app.plugins.loadManifests)await app.plugins.loadManifests(); "
        "await app.plugins.enablePluginAndSave(%s); "
        "return {requested:%s,loaded:!!app.plugins.plugins[%s]}" % (
            json.dumps(plugin_id), json.dumps(plugin_id), json.dumps(plugin_id)
        )
    )
    obs.close()
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        try:
            check = ObsForVault(cdp_port, str(vault), timeout=5)
            loaded = check.js("return !!app.plugins.plugins[%s]" % json.dumps(plugin_id))
            check.close()
            if loaded:
                result["loaded"] = True
                return result
        except Exception:
            pass
        time.sleep(0.2)
    return result


def launch_and_run(run_dir: Path, label: str, profile: Path, cdp_port: int, vault: Path, command: list[str], plugin_id: str | None = None) -> None:
    logs = run_dir / "evidence"
    logs.mkdir(exist_ok=True)
    log_path = logs / f"{label}-obsidian.log"
    binary = "/Applications/Obsidian.app/Contents/MacOS/Obsidian"
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    with log_path.open("wb") as log:
        proc = subprocess.Popen(
            [binary, f"--user-data-dir={profile}", f"--remote-debugging-port={cdp_port}"],
            cwd=BRIDGE,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            env=env,
        )
        try:
            obs = ObsForVault(cdp_port, str(vault), timeout=75)
            obs.close()
            if plugin_id:
                plugin_result = enable_fixture_plugin(cdp_port, vault, plugin_id)
                (logs / f"{label}-plugin-enable.json").write_text(json.dumps(plugin_result, indent=2) + "\n", encoding="utf-8")
            subprocess.run(command, cwd=BRIDGE, check=True, env=env)
        finally:
            stop(proc, cdp_port)


def main() -> None:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    resume = len(sys.argv) == 2
    if len(sys.argv) > 2:
        raise SystemExit("usage: run_round.py [existing-run-directory-to-resume]")
    if resume:
        run_dir = Path(sys.argv[1]).expanduser().resolve()
        if not (run_dir / "baseline/evidence/repro_v11.json").exists():
            raise SystemExit("resume requires completed baseline evidence; refusing to rerun or invent it")
    else:
        run_id = datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
        run_dir = BRIDGE / "probe/runs" / ("w2-" + run_id)
        subprocess.run([sys.executable, "-B", str(PROBE / "make_fixtures.py"), str(run_dir)], cwd=BRIDGE, check=True, env=env)
    ports = json.loads((run_dir / "ports.json").read_text(encoding="utf-8"))
    baseline_vault = run_dir / "baseline/vault"
    host_vault = run_dir / "host/vault"
    ui_vault = run_dir / "ui/vault"

    if not resume:
        launch_and_run(
            run_dir, "baseline", run_dir / "baseline/userdata", ports["baseline_cdp"], baseline_vault,
            [sys.executable, "-B", str(PROBE / "repro_v11.py"), str(baseline_vault), str(ports["baseline_cdp"])],
            plugin_id="pk-linkfirst",
        )
    if not (run_dir / "host/evidence/host_probe.json").exists():
        launch_and_run(
            run_dir, "host", run_dir / "host/userdata", ports["host_cdp"], host_vault,
            [sys.executable, "-B", str(PROBE / "run_host_probe.py"), str(host_vault), str(ports["host_listener"]), str(ports["host_cdp"])],
            plugin_id="pk-r12-host-probe",
        )
    if not (run_dir / "ui/evidence/ui_probe.json").exists():
        launch_and_run(
            run_dir, "ui", run_dir / "ui/userdata", ports["ui_cdp"], ui_vault,
            [sys.executable, "-B", str(PROBE / "run_ui_probe.py"), str(ui_vault), str(ports["ui_cdp"]), str(ports["disabled_listener"]), str(ports["timeout_listener"])],
        )
    print(json.dumps({"run_directory": str(run_dir), "ports": ports, "evidence_directory": str(run_dir / "evidence")}, indent=2))


if __name__ == "__main__":
    main()
