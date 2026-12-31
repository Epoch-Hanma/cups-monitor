#!/bin/bash
set -euo pipefail
# Removes only the optional startup unit created by install.sh.
unit=/etc/systemd/system/cups-monitor.service
if [[ -f "$unit" ]]; then
  root="$(dirname "$(realpath "$0")")"
  if ! grep -Fxq "ExecStart=/usr/bin/python3 $root/main.py" "$unit"; then
    echo "The service does not point to this installation; refusing to remove it."
    exit 1
  fi
  sudo systemctl disable --now cups-monitor.service
  sudo rm -- "$unit"
  sudo systemctl daemon-reload
  echo "Startup service removed. Source, configuration and Waveshare driver retained."
else
  echo "No installed cups-monitor.service found."
fi
