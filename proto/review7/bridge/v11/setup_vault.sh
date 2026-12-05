#!/bin/sh
# Installs the PKF 0.11 bridge prototype into a vault: setup_vault.sh <vault>
# - the plugin (id pk-linkfirst, so an earlier test install is replaced in place)
# - the starter types and their templates, plus meeting (to show name_format), from ../library
# - the manifest (a feature-enable write: types, knowledge, action, obsidian)
# - Obsidian's Templates and Daily notes configuration, and the Journal folder
# - Obsidian settings back to its defaults, except the recommended "Automatically update internal links: on"
# - the "Try 0.11" note. Nothing else in the vault is changed.
set -e
V="$1"; HERE="$(cd "$(dirname "$0")" && pwd)"; LIB="$HERE/../library"
mkdir -p "$V/.obsidian/plugins/pk-linkfirst" "$V/plainkeep/types" "$V/templates" "$V/Journal"
cp "$HERE/plugin/main.js" "$HERE/plugin/manifest.json" "$V/.obsidian/plugins/pk-linkfirst/"
for t in note source capture task project entry person meeting; do
  cp "$LIB/plainkeep/types/$t.type.md" "$V/plainkeep/types/"
  T="$(printf '%s' "$t" | awk '{print toupper(substr($0,1,1)) substr($0,2)}')"
  cp "$LIB/templates/$T template.md" "$V/templates/"
done
[ -e "$V/plainkeep/vault.md" ] || printf -- '---\ntype: vault\nid: pk_testvault0000000001\nformat: "0.11"\nfeatures:\n  - types\n  - knowledge@0.11\n  - action@0.11\n  - obsidian@0.11\ntemplates: templates\n---\nA test vault for the plainkeep 0.11 bridge prototype.\n' > "$V/plainkeep/vault.md"
cp "$HERE/Try 0.11.md" "$V/Try 0.11.md"
python3 - "$V" <<'PY'
import json, sys, pathlib
ob = pathlib.Path(sys.argv[1]) / ".obsidian"
app = json.loads((ob / "app.json").read_text() or "{}") if (ob / "app.json").exists() else {}
for k in ("newFileLocation", "newFileFolderPath", "showInlineTitle"):   # back to Obsidian's defaults
    app.pop(k, None)
app["alwaysUpdateLinks"] = True                                         # the one recommended setting
(ob / "app.json").write_text(json.dumps(app, indent=2))
(ob / "templates.json").write_text(json.dumps({"folder": "templates"}, indent=2))
(ob / "daily-notes.json").write_text(json.dumps({"folder": "Journal", "format": "YYYY-MM-DD", "template": "templates/Entry template"}, indent=2))
cp = ob / "core-plugins.json"
core = json.loads(cp.read_text()) if cp.exists() else {}
core.update({"templates": True, "daily-notes": True})
cp.write_text(json.dumps(core, indent=2))
cm = ob / "community-plugins.json"
pl = json.loads(cm.read_text()) if cm.exists() else []
if "pk-linkfirst" not in pl: pl.append("pk-linkfirst")
cm.write_text(json.dumps(pl, indent=2))
PY
echo "set up $V"
