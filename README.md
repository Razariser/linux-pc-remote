# linux-pc-remote

Control your Linux PC from your phone's browser: trackpad, keyboard, screenshot,
volume, media, lock, sleep, reboot, power off, optional shell.

## Run
    bash install.sh                  # installs dependencies, enables auto-start
or, without bash (install the packages yourself)
    python3 server.py --install      # auto-start at login
    python3 server.py                # run now; add --allow-shell for remote commands

The phone page remembers the token and reconnects by itself. Bookmark it using
`http://<pc-name>.local:8765` (needs Avahi) or a Tailscale address, so IP changes
don't break it. To start after a reboot with nobody at the PC, enable automatic
login in your desktop settings (anyone at the PC then gets your session).
To disable auto-start, delete `~/.config/autostart/pc-remote.desktop`.

Open the printed address on your phone and enter the token.

## Use from any network
`bash install.sh` sets up Tailscale. Install the Tailscale app on your phone, sign in
with the same account and open the address the installer prints.

## Requirements
X11 session. On Wayland, mouse, keyboard and screenshot do not work reliably.

## Security
- Traffic is plain HTTP. Use it only on a trusted home network.
- For access from outside, use Tailscale and `--host <tailscale-ip>`. Never port-forward it.
- Anyone with the token controls the PC. With `--allow-shell`, they can run any command as you.
- Reset the token: delete `~/.config/pc-remote/token` and restart.
