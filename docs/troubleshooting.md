# Troubleshooting

Start with the least invasive diagnostic. This monitor does not administer
CUPS or change the printer configuration.

## No display or touch

- Verify V4 **Touch** HAT and the official TP_lib driver, not the regular V4
  e-paper library.
- Check devices: `ls /dev/spi* /dev/i2c*`. Enable SPI and I²C if absent.
- Verify dependencies with `./install.sh` and confirm user access groups:
  `groups`, `ls -l /dev/spidev0.0 /dev/i2c-1`.
- When needed on Raspberry Pi OS, add the current user to existing gpio,
  spi and i2c groups with `sudo usermod -aG gpio,spi,i2c "$USER"`. Log out
  and back in before retesting.
- Stop the service before running `python3 main.py --touch-test`.
- If the display is upside down, change the rotation between 90 and 270.
  If the visible targets and translated corners still differ, capture the
  four raw coordinate pairs for a hardware-specific report.
- Test vendor demo independently if the hardware adapter fails.

## CUPS unavailable or unknown job count

- Verify the server with `python3 main.py --check` (redact any private data).
- Confirm the configured host and port, certificate trust, firewall and
  server access policies. The local loopback example is not appropriate
  for every remote installation.
- On the print server, `systemctl status cups --no-pager` and `lpstat -t`
  reveal scheduler and queue status.
- Unknown queue count means the current user could not query jobs. Missing
  document/owner attributes can be normal under server privacy policies.
- CUPS connectivity does not prove physical print success.

### v0.3 development setup

- If Save fails, inspect `journalctl -u cups-monitor.service` or the manual
  program output. Ensure the INI and its parent directory are writable by the
  account running the monitor; never run it as root just to save a setting.
- If local socket mode fails, confirm `ls -l /run/cups/cups.sock` on the Pi
  and compare `lpstat -H`. Restore TCP + TLS from Setup or edit the INI
  after stopping the monitor.
- Use Maintenance → Diagnostics to inspect local systemd status, latest query
  error and local system resource information. When monitoring a remote CUPS
  server, the local service status is not the remote scheduler status.
- If preferences were changed externally, restart the monitor before saving
  through the touchscreen.

## Printing works locally but not remotely, or vice versa

Use an explicit server when testing a local/remote CUPS client:

```bash
lpstat -H
lpstat -h PRINT_SERVER:631 -E -p -v
printf 'CUPS diagnostic test\n' | lp -h PRINT_SERVER:631 -E -d QUEUE_NAME -
```

Replace the placeholders with your actual CUPS server and queue. Inspect
`lpstat -W not-completed -o` and `lpstat -W completed -o` separately.
An accepted request or a finished job record is not proof that a physical
page was produced. If diagnosing filters, temporarily use
`sudo cupsctl --debug-logging` and after the test
`sudo cupsctl --no-debug-logging`. Filter logs by the relevant job ID rather
than sharing all background monitoring traffic.

## Optional HP LaserJet P2035 case study

The P2035 supports PCL5e and host-based printing. An original ARMv6 Pi
installation had the HPLIP PPD requiring a proprietary plugin, with no
plugin state file. The open-source `printer-driver-foo2zjs` and
`printer-driver-foo2zjs-common` packages installed a recommended
`Foomatic/foo2zjs-z1` PPD for that model. A separate test queue using the
native `usb://` backend allowed testing before migrating the original
shared queue.

This is independent of CUPS Monitor and is not needed for other models.
Inspect the actual driver with `lpinfo -m | grep -i p2035` and actual device
URI with `sudo lpinfo -v`. Do not copy somebody else's printer serial number
or remove a functioning driver. Verify physical printing, back up the PPD
and CUPS configuration, and preserve sharing before changing a production
queue.

References: [HP specifications](https://support.hp.com/us-en/product/product-specs/hp-laserjet-p2035-printer-series/3662025),
[foo2zjs driver](https://openprinting.github.io/foomatic/driver/foo2zjs),
[CUPS administration](https://openprinting.github.io/cups/doc/admin.html).

## Service

```bash
systemctl status cups-monitor.service --no-pager -l
journalctl -u cups-monitor.service -b --no-pager
```

Stop the installed service before swapping directories or running a test.
Use the old installation's uninstaller when upgrading from another
checkout, and then install the service from the new checkout.
