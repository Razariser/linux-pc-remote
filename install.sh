#!/usr/bin/env bash
# Installs dependencies and a user service. Run as your normal user.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
PKGS="python3 xdotool scrot playerctl pulseaudio-utils"
if command -v apt-get >/dev/null; then sudo apt-get install -y $PKGS
elif command -v dnf >/dev/null; then sudo dnf install -y $PKGS
elif command -v pacman >/dev/null; then sudo pacman -S --needed --noconfirm python xdotool scrot playerctl libpulse
else echo "Install manually: $PKGS"; fi

# remove the service from the earlier version, if present
systemctl --user disable --now pc-remote 2>/dev/null || true
rm -f ~/.config/systemd/user/pc-remote.service
python3 "$DIR/server.py" --install
