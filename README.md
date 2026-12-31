# CUPS Monitor

A lightweight, read-only printer status dashboard for Raspberry Pi and the
**Waveshare 2.13-inch Touch e-Paper HAT V4**. Monitor a local or remote CUPS
server from a compact, touch-enabled monochrome screen.

**Version 0.3.0** · Python 3 · MIT

> **Stable release:** [Download CUPS Monitor v0.3.0](https://github.com/Epoch-Hanma/cups-monitor/releases/download/v0.3.0/cups-monitor-v0.3.0.zip).
> The maintainer reports on-device testing complete. See the [release notes](https://github.com/Epoch-Hanma/cups-monitor/releases/tag/v0.3.0).

[![ChatGPT-Assisted Development](https://img.shields.io/badge/Development-ChatGPT%20Assisted-10A37F)](https://chatgpt.com/)

![CUPS Monitor dashboard, showing an idle printer and an empty queue](previews/home-idle.png)

## Features

- Automatically discover printers and monitor CUPS/IPP over encrypted TCP or the local CUPS Unix socket.
- Show the number of visible jobs, printing status, printer state reasons,
  queue pagination and printer selection.
- Navigate five touch pages: **Home**, **Queue**, **Printer**, **System**
  and **Setup**.
- Poll CUPS independently of the display, with a hard timeout and reconnection.
- Refresh the e-paper display **only when its visible pixels change**. No
  clock-driven refreshes or scheduled daily clears. A manual Force Full Refresh
  action is available for ghosting, and saving a new orientation redraws the panel.
- Sleep the panel after inactivity while keeping touch detection available.
- Edit CUPS and display preferences from the touchscreen, with Save/Back and
  discard confirmation.
- Run on-demand connection checks, local diagnostics, touch tests, monitor
  restart and preference reset; no printer or CUPS administrative changes.
- Support optional automatic startup via systemd.
- Run offline previews and automated tests without a Pi, GPIO, or CUPS server.

![Sample screenshots of idle, printing, stopped, disconnected, queue, printer, system and setup screens](previews/overview.png)

*Screenshots are generated at the actual 250 × 122 pixel resolution using
synthetic data, then enlarged in the overview for legibility.*

## Compatibility

| Component | Tested configuration |
|---|---|
| Raspberry Pi | Original Raspberry Pi Zero W v1.1, ARMv6 |
| OS | Raspberry Pi OS / Raspbian 11 Bullseye, 32-bit |
| Display | Waveshare 2.13-inch **Touch** e-Paper HAT V4 |
| Touch | GT1151 via I²C; SPI display |
| Resolution | 250 × 122 landscape (122 × 250 native) |
| Python | Python 3.9-compatible syntax; distribution packages |
| CUPS | CUPS 2.3, PyCUPS 2.0.1 |

The v0.2 dashboard, touch navigation and systemd startup were verified on
this original Pi Zero W hardware. The v0.3.0 additions passed offline tests,
and the maintainer reports on-device testing complete. Other Raspberry Pi
models and operating systems have not been physically validated. The monitor is printer-agnostic:
it uses CUPS queues, not model-specific USB drivers. End-to-end monitoring
depends on the status and job information returned by the CUPS backend.

## Quick start

These steps assume an existing working CUPS server. CUPS can run on the Pi
or elsewhere on the LAN. The monitor does not install or reconfigure it.

### 1. Prepare hardware and driver

Attach the HAT while the Pi is powered off. Enable SPI and I²C using:

```bash
sudo raspi-config
```

Under Interface Options, enable SPI and I2C. Reboot if requested.

Install Git, then obtain the official **Touch e-Paper HAT** driver if it is not
already installed:

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/waveshareteam/Touch_e-Paper_HAT.git ~/Touch_e-Paper_HAT
```

If that directory already exists, use the existing driver. Do not overwrite it.
The monitor specifically requires the `TP_lib` V4 touchscreen driver, not the
similarly named standalone e-Paper V4 driver. See the
[Waveshare manual](https://www.waveshare.com/wiki/2.13inch_Touch_e-Paper_HAT_Manual)
for hardware details and vendor demonstrations.

### 2. Obtain the monitor

Clone or download this repository and enter its root. Replace
`YOUR_USERNAME` with the repository owner:

```bash
git clone https://github.com/YOUR_USERNAME/cups-monitor.git
cd cups-monitor
```

If you extracted an archive, just enter the extracted folder.

### 3. Configure and install

```bash
cp config.example.ini config.ini
nano config.ini
./install.sh
```

Set `host` to your CUPS endpoint (for example, the local address of the print
server). The public example defaults to `127.0.0.1:631`; set it to the server's
LAN IP/hostname if needed. Set `driver_path` to the vendor's
`Touch_e-Paper_HAT/python/lib` directory if using a different installation.
The installer creates a local config from the example if missing, but never
overwrites an existing one.

Run the installer as your normal Pi user. It uses sudo only for dependencies
and optional service setup. On Raspberry Pi OS, install the system packages
rather than trying to compile PyCUPS or GPIO packages from pip on ARMv6.

**Do not commit your local config.ini or diagnostic logs.** The example is
safe to share and local configurations are ignored by Git.

### 4. Check CUPS, touch and display

```bash
# Query the configured server; no GPIO access.
python3 main.py --check

# Tap TL, TR, BL and BR in order; Ctrl+C exits.
python3 main.py --touch-test

# Draw a single live frame and sleep the panel.
python3 main.py --once

# Start interactive monitoring.
python3 main.py
```

For touch calibration, confirm the corner printed in the terminal matches the
displayed target. If the display is upside down, change `rotation` from 90 to
270 in the config and retry. See [troubleshooting](docs/troubleshooting.md)
for driver, permissions, TLS and print issues.

### 5. Optional startup service

After manual testing, stop the application with Ctrl+C, then:

```bash
./install.sh --service
systemctl status cups-monitor.service --no-pager
journalctl -u cups-monitor.service -b --no-pager
```

The unit runs under the installing user and points at this checkout. Do not
move the checkout while the service is installed. Stop the service before using
any manual display or touch test.

| Action | Command |
|---|---|
| Stop | `sudo systemctl stop cups-monitor.service` |
| Start | `sudo systemctl start cups-monitor.service` |
| Restart after config edit | `sudo systemctl restart cups-monitor.service` |
| Follow logs | `journalctl -u cups-monitor.service -f` |
| Disable/remove this service | `./uninstall.sh` |

The uninstaller removes the startup unit only; your files, CUPS configuration
and vendor driver stay installed.

## Configuration reference

| Option | Example/default | Meaning |
|---|---|---|
| `[cups] host` | `127.0.0.1` | CUPS host or IP |
| `port` | `631` | IPP/TLS port |
| `connection` | `tls` | TLS TCP or `local` Unix socket |
| `poll_seconds` | `5` | CUPS polling interval |
| `timeout_seconds` | `12` | Hard deadline per query |
| `printer` | blank | Discover all queues; or exact queue name |
| `show_job_details` | `no` | Opt in to document names and owners |
| `[display] driver_path` | `~/Touch_e-Paper_HAT/python/lib` | Vendor driver path |
| `rotation` | `90` | Landscape orientation: 90 or 270 |
| `touch_poll_seconds` | `0.05` | Touch sample interval |
| `min_auto_refresh_seconds` | `0` | Optional rate limit for **changed** frames |
| `full_after_partials` | `20` | Full redraw on next changed frame after N partials |
| `sleep_after_seconds` | `30` | Sleep panel after inactivity |
| `invert` | `no` | Invert all UI pixels |
| `default_screen` | `HOME` | Initial tab (HOME, QUEUE, PRINTER, SYSTEM, SETUP) |

The public configuration hides job titles and usernames by default. Set
`show_job_details=yes` to display them when CUPS permits access.

CUPS OK means that printer enumeration succeeded. This does not prove a
physical USB device is connected or that a page has printed. The queue count
is the number of jobs visible to the configured CUPS user; missing or
restricted values are shown as unknown.

### Refresh policy

The app compares the candidate monochrome bitmap with the last transmitted
bitmap. CUPS polls, expired timers, and repeated actions with identical pixels
do not cause a hardware refresh. The system information page captures a
snapshot when opened or re-tapped and on CUPS connection transitions; uptime
and successful-poll timestamps are not continuously redrawn. Setup → Maintenance →
**CHECK CUPS NOW** requests a poll and displays the result only when the
visible feedback changes. Explicit **FORCE FULL REFRESH** is the only
manual override of identical-frame comparison, apart from an orientation change.

Startup, wake on a new frame, and the next changed frame after the configured
partial-refresh count use a full update. The panel retains its image when
asleep. A job that starts and finishes between polls may be missed.

**Display care:** The vendor recommends conservative refresh intervals and
occasional full refreshes. Change-only operation deliberately avoids scheduled
daily updates; rapid job activity or navigation can still cause frequent
refreshes. To protect the panel in a busy installation, set
`min_auto_refresh_seconds=180` to rate-limit changed automatic frames, while
retaining change-only behavior. See the [vendor manual](https://www.waveshare.com/wiki/2.13inch_Touch_e-Paper_HAT_Manual).

## Touchscreen setup

![Setup menu](previews/setup.png)

Tap **SETUP** on the bottom navigation bar, then choose:

| Menu | Controls |
|---|---|
| **CUPS** | TLS TCP/local socket, editable host and port, polling interval, timeout, discovered printer filter, show/hide job names and owners |
| **Display** | Refresh rate limit, full refresh threshold, idle sleep, rotation, invert, default screen, touch polling |
| **Maintenance** | Check CUPS now, force full refresh, diagnostics, touch test, restart app, reset preferences |
| **About** | Version, target hardware, project, license, AI development credits |

The small display uses **< / >** to move between settings and **− / +** to cycle
through safe presets. Host and port use a compact character keyboard: tap
**EDIT**, use **NEXT KEYS**, **DEL** or **CLEAR**, then **OK**. The host editor
supports DNS names, IPv4 and IPv6 literals, not URL prefixes or credentials.
**SAVE** validates all edits and writes the local INI atomically; **BACK** or
another tab prompts before discarding unsaved changes. A save may rewrite INI
comments, but preserves recognized and unrecognized options. Concurrent external
edits are not overwritten; restart the monitor to read the edited file.

Existing v0.2 config files remain compatible. TLS remains the default for
TCP; local mode explicitly uses `/run/cups/cups.sock` and does not send TCP
requests. Only select local mode when CUPS runs on the same Pi and the user
has access to that socket. The TCP host and port are retained when local
mode is selected, so you can switch back. These options never modify CUPS
configuration, enable services, or submit jobs. The vendor driver path is
still an installation-time setting edited in the INI.

Display changes apply immediately after saving. CUPS changes invalidate old
results and trigger a new read-only poll. Startup screen applies on restart.
The maintenance diagnostics are sampled on demand, with local CUPS/systemd
service status, latest monitor error, CPU/RAM use, disk space and Wi-Fi/IP.
No log lines are exported or sent anywhere. Monitor restart re-executes the
Python program after hardware cleanup; an already-running bounded CUPS query
may delay restart. Reset preferences keeps the endpoint, printer filter and
vendor driver path, but resets display/polling/privacy preferences.

## Offline development and previews

On a Linux desktop or CI runner, install Python 3, Pillow and DejaVu fonts.
No actual CUPS installation or GPIO is needed.

```bash
sudo apt install -y fonts-dejavu-core python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python main.py --preview local-previews
```

Previews use the public example config by default, even if a local config
exists, so captured previews do not reveal your private endpoint. Pass
`--config` explicitly only if you deliberately want a different preview config.
The regression suite checks 48 hours of simulated inactivity with no
additional redraws, visible state changes, CUPS timeout handling, touch
coordinate transforms, page navigation, atomic settings persistence, stale-poll
rejection, manual full refresh, and mocked panel refresh/sleep.

See [architecture](docs/architecture.md), [contributing](CONTRIBUTING.md) and
the [changelog](CHANGELOG.md).

## Test v0.3.0 beside a working v0.2 installation

To try the new version without replacing a working installation, stop the
installed service first. Download the ZIP, unzip it in your home directory,
and then run:

```bash
sudo systemctl stop cups-monitor.service
cd ~/cups-monitor-v0.3.0
# Copy your actual working v0.2 config (adjust path if needed).
cp ~/cups-monitor-v0.2/config.ini config.ini
chmod 600 config.ini
./install.sh
python3 main.py --check
python3 main.py
```

Exit with Ctrl+C and restore your working monitor with
`sudo systemctl start cups-monitor.service`. This manual test does not replace
the existing service or modify the original config.

## Upgrade from the standalone v0.2 ZIP

Stop the old monitor. If running as a systemd service, run its original
`uninstall.sh` before enabling the new checkout. Copy the old local config
to the new checkout (do not commit it), keeping `min_auto_refresh_seconds=0`
for immediate change-only updates. Test manually before enabling startup
again. Do not run both versions simultaneously.

## Development roadmap

| Version | Focus | Status |
|---|---|---|
| **v0.2.0** | Change-only e-paper monitoring | Stable baseline |
| **v0.3.0** | Interactive setup and maintenance | Stable |
| **v0.4.0** | Enhanced diagnostics and print history | Planned |
| **v0.5.0** | Optional CUPS administration | Planned |
| **v1.0.0** | Hardware-tested stable release | Planned |

See [ROADMAP.md](ROADMAP.md) for milestones and design principles.

## AI-Assisted Development

This project was developed collaboratively with OpenAI's ChatGPT.

ChatGPT assisted with software architecture, Python development, touchscreen
integration, documentation, automated testing, and repository preparation.

Hardware testing, deployment, troubleshooting, requirements, and design
decisions were performed in collaboration with the project maintainer,
[Epoch-Hanma](https://github.com/Epoch-Hanma).

The application was tested on a Raspberry Pi Zero W v1.1 running Raspbian
Bullseye with a Waveshare 2.13-inch Touch e-Paper HAT V4.

## License and credits

Original CUPS Monitor source is available under the [MIT License](LICENSE).
This repository does **not** redistribute the Waveshare driver, HP printer
drivers, Python libraries, printer firmware or CUPS code. Those are separate
dependencies under their own licenses.

- [Waveshare Touch e-Paper HAT driver](https://github.com/waveshareteam/Touch_e-Paper_HAT)
- [Waveshare 2.13-inch Touch e-Paper HAT documentation](https://www.waveshare.com/wiki/2.13inch_Touch_e-Paper_HAT_Manual)
- [OpenPrinting CUPS](https://openprinting.github.io/cups/)
- [PyCUPS](https://github.com/OpenPrinting/pycups)
- [Pillow](https://python-pillow.github.io/)

See [security and privacy](SECURITY.md). This is an independent community
project, not an official Waveshare, HP, Raspberry Pi or OpenPrinting product.
