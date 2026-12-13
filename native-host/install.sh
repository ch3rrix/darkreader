#!/usr/bin/env bash
# Register the Dark Reader KDE native messaging host for Chrome Beta,
# and for Chrome / Chromium if their profiles exist. Flatpak browsers are not supported.
set -euo pipefail

NAME="org.darkreader_kde.host"
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOST="$DIR/kde_colors_host.py"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"

chmod +x "$HOST"
ID="$(python3 "$DIR/extension_id.py")"

targets=("$CONFIG/google-chrome-beta")
for b in google-chrome chromium; do
    [[ -d "$CONFIG/$b" ]] && targets+=("$CONFIG/$b")
done

for t in "${targets[@]}"; do
    mkdir -p "$t/NativeMessagingHosts"
    out="$t/NativeMessagingHosts/$NAME.json"
    python3 - "$out" "$HOST" "$ID" "$NAME" <<'PY'
import json, sys
out, host, ext_id, name = sys.argv[1:]
with open(out, "w") as f:
    json.dump({
        "name": name,
        "description": "Dark Reader KDE: colors from the Plasma color scheme",
        "path": host,
        "type": "stdio",
        "allowed_origins": ["chrome-extension://%s/" % ext_id],
    }, f, indent=2)
    f.write("\n")
PY
    echo "Installed $out"
done
echo "Extension ID: $ID"
