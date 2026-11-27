#!/usr/bin/env python3 -B
"""Case 8 (version gating): the exact app version, installer build, Electron/Chrome, plugin versions, and which
CLI instance answers when two Obsidian instances run (only the isolated one has the CLI enabled)."""
import plistlib
import subprocess

import h

JS = r"""
return {apiVersion: obsidian.apiVersion, installer: require('electron').ipcRenderer.sendSync('version'), userAgent: navigator.userAgent,
        electron: process.versions.electron, chrome: process.versions.chrome, node: process.versions.node, platform: process.platform, arch: process.arch,
        plugins: Object.fromEntries(Object.values(app.plugins.manifests).map(m => [m.id, m.version])),
        vault: app.vault.adapter.getBasePath()};
"""


def main():
    o = h.obs()
    v = o.js(JS)
    info = plistlib.load(open("/Applications/Obsidian.app/Contents/Info.plist", "rb"))
    v["bundle"] = {k: info.get(k) for k in ("CFBundleShortVersionString", "CFBundleVersion", "LSMinimumSystemVersion")}
    v["macos"] = subprocess.run(["sw_vers"], capture_output=True, text=True).stdout
    cli = "/Applications/Obsidian.app/Contents/MacOS/obsidian-cli"
    v["cli_version"] = subprocess.run([cli, "version"], capture_output=True, text=True, timeout=20).stdout.strip()
    v["cli_vault_path"] = subprocess.run([cli, "vault"], capture_output=True, text=True, timeout=20).stdout.strip()
    v["run_label"] = h.RUN
    print(v)
    h.save("t8_version", v)


if __name__ == "__main__":
    main()
