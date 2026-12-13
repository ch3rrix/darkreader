#!/usr/bin/env bash
# Remove the Dark Reader KDE native messaging host registrations.
set -euo pipefail

NAME="org.darkreader_kde.host"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"

for b in google-chrome-beta google-chrome chromium; do
    f="$CONFIG/$b/NativeMessagingHosts/$NAME.json"
    if [[ -f "$f" ]]; then
        rm -- "$f"
        echo "Removed $f"
    fi
done
