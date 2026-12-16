#!/usr/bin/env bash
# Installs dependencies, Tailscale and auto-start. Run as your normal user.
# Usage: bash install.sh [--allow-shell]
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
PKGS="python3 curl xdotool scrot playerctl pulseaudio-utils"
if command -v apt-get >/dev/null; then sudo apt-get install -y $PKGS
elif command -v dnf >/dev/null; then sudo dnf install -y $PKGS
elif command -v pacman >/dev/null; then sudo pacman -S --needed --noconfirm python curl xdotool scrot playerctl libpulse
else echo "Install manually: $PKGS"; fi

# remove the service from the earlier version, if present
systemctl --user disable --now pc-remote 2>/dev/null || true
rm -f ~/.config/systemd/user/pc-remote.service
python3 "$DIR/server.py" --install "$@"

# Tailscale: reach this PC from any network, without opening it to the internet
command -v tailscale >/dev/null || curl -fsSL https://tailscale.com/install.sh | sh
if command -v systemctl >/dev/null; then sudo systemctl enable --now tailscaled; fi
echo "Sign in using the link below (first time only)."
sudo tailscale up
echo
echo "On your phone: install Tailscale, sign in with the same account, then open"
echo "http://$(tailscale ip -4 | head -n1):8765"
