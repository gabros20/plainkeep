#!/bin/sh
# Adds the link-first fixtures, settings and plugin to a vault: setup_vault.sh <vault>
set -e
V="$1"; HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$V/notes" "$V/.obsidian/plugins/pk-linkfirst"
[ -e "$V/Home.md" ] || printf '# Home\n\nThis week: the [[Kitchen plan]] and [[Garden ideas]].\n' > "$V/Home.md"
[ -e "$V/notes/weekly.md" ] || printf '# Weekly\n\n- Price the [[Kitchen plan#Budget|budget]]\n- Back to [[Home]]\n- Literal, not a link: `[[Kitchen plan]]`\n' > "$V/notes/weekly.md"
[ -e "$V/try-this.md" ] || cp "$HERE/try-this.md" "$V/try-this.md"
cp "$HERE/plugin/main.js" "$HERE/plugin/manifest.json" "$V/.obsidian/plugins/pk-linkfirst/"
python3 - "$V" <<'PY'
import json, sys, pathlib
ob = pathlib.Path(sys.argv[1]) / ".obsidian"
app = json.loads((ob / "app.json").read_text() or "{}") if (ob / "app.json").exists() else {}
app.update({"newFileLocation": "folder", "newFileFolderPath": "notes", "showInlineTitle": False, "alwaysUpdateLinks": True})
(ob / "app.json").write_text(json.dumps(app, indent=2))
cp = ob / "community-plugins.json"
pl = json.loads(cp.read_text()) if cp.exists() else []
if "pk-linkfirst" not in pl: pl.append("pk-linkfirst")
cp.write_text(json.dumps(pl, indent=2))
PY
echo "set up $V"
