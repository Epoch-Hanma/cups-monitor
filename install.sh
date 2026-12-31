#!/bin/bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
root="$PWD"
if [[ "$EUID" -eq 0 ]]; then
  echo "Run this script as your regular Pi user, not with sudo."
  exit 1
fi
case "${1:-}" in
  "") ;;
  --service) ;;
  *) echo "Usage: ./install.sh [--service]"; exit 1 ;;
esac

# Never overwrite a local configuration when upgrading.
if [[ ! -e config.ini ]]; then
  (umask 077; cp config.example.ini config.ini)
  echo "Created config.ini. Edit the CUPS host and display driver path as needed."
fi

sudo apt-get install -y python3-cups python3-pil python3-spidev python3-smbus \
  python3-gpiozero python3-rpi.gpio fonts-dejavu-core

/usr/bin/python3 -c 'import cups, PIL, spidev, smbus, gpiozero, RPi.GPIO; assert hasattr(cups,"HTTP_ENCRYPT_ALWAYS") and hasattr(cups,"HTTP_ENCRYPT_NEVER")'
/usr/bin/python3 - <<'PY'
from settings import ROOT, load_config
from pathlib import Path
c = load_config(ROOT/"config.ini")
p = Path(c["driver_path"])/"TP_lib"
for f in ("epd2in13_V4.py", "gt1151.py", "epdconfig.py"):
    if not (p/f).is_file():
        raise SystemExit("Missing touchscreen driver: "+str(p/f))
print("Driver files and dependencies found.")
PY

if [[ "${1:-}" == "--service" ]]; then
  # Keep path interpolation safe for systemd. Default extraction path is valid.
  if [[ ! "$root" =~ ^/[a-zA-Z0-9._/-]+$ ]]; then
    echo "Install in a path without spaces or special characters."
    exit 1
  fi
  if [[ -e /etc/systemd/system/cups-monitor.service ]]; then
    echo "cups-monitor.service already exists. Inspect or remove it first."
    exit 1
  fi
  user="$(id -un)"
  unit="$(mktemp)"
  trap 'rm -f "$unit"' EXIT
  cat > "$unit" <<UNIT
[Unit]
Description=Read-only CUPS monitor for Waveshare Touch e-Paper HAT V4
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=$user
WorkingDirectory=$root
ExecStart=/usr/bin/python3 $root/main.py
Restart=on-failure
RestartSec=8
TimeoutStopSec=60
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
UNIT
  sudo install -m 0644 "$unit" /etc/systemd/system/cups-monitor.service
  sudo systemctl daemon-reload
  sudo systemctl enable --now cups-monitor.service
  echo "Service enabled. Check with: systemctl status cups-monitor.service"
else
  echo "Dependencies ready. Test with: python3 main.py --check"
  echo "After manual testing, run: ./install.sh --service"
fi
