# CUPS Monitor roadmap

This is the planned progression for CUPS Monitor on Raspberry Pi and the
Waveshare 2.13-inch Touch e-Paper HAT V4. Features may change based on testing
and contributor feedback. Development is intentionally incremental so the
monitor remains lightweight enough for the original Pi Zero W.

| Version | Status | Focus |
|---|---|---|
| v0.2.0 | Previous baseline | Read-only monitoring with change-only e-paper refresh |
| v0.3.0 | Stable release | Interactive setup, persistent settings and maintenance |
| v0.4.0 | Planned | Enhanced diagnostics, system information and print history |
| v0.5.0 | Planned | Optional CUPS administration |
| v1.0.0 | Planned | Stable, documented, hardware-tested public release |

## v0.2.0 — baseline

- [x] Independent CUPS polling and e-paper updates only when visible content changes.
- [x] Home, Queue, Printer, System and Setup touchscreen pages.
- [x] Panel sleep, partial/full refresh handling, connection recovery and optional systemd startup.
- [x] Original Pi Zero W / Bullseye / V4 HAT dashboard and touchscreen validation.

## v0.3.0 — interactive setup and maintenance

- [x] CUPS, Display, Maintenance and About menus.
- [x] Edit CUPS connection, host, port, printer filter, polling, timeout and job privacy.
- [x] Local Unix socket option; TLS for remote TCP.
- [x] Display refresh limits, full refresh threshold, sleep, rotation, inversion and startup page.
- [x] Atomic configuration saves and confirmation before discarding changes.
- [x] On-demand CUPS and display checks, touch test, local diagnostics, restart and reset.
- [x] Offline regression tests and native-resolution previews.
- [x] Maintainer reports on-device testing complete.
- [x] Prepare the stable v0.3.0 release with a versioned installation ZIP.
- [ ] Record detailed hardware test results as they become available.

## v0.4.0 — monitoring depth

- [ ] Enhanced system and service diagnostics.
- [ ] Improved printer and queue status, with clearer error messages.
- [ ] Print history and recent job outcomes, subject to CUPS permissions and retention settings.
- [ ] Optional privacy-conscious history display (no job names or owners by default).
- [ ] Measure CPU, memory and screen-refresh behavior on the original Pi Zero W.

## v0.5.0 — optional administration

- [ ] Optional test-page printing.
- [ ] Optional queue and printer pause/resume.
- [ ] Optional job cancellation with confirmation.
- [ ] Explicit opt-in, appropriate CUPS authentication and permissions, and clear action confirmations.
- [ ] Keep read-only monitoring as the default; no automatic or privileged print actions.

## v1.0.0 — stable release

- [ ] Complete hardware testing and document supported configurations.
- [ ] Validate upgrades, rollback, startup, recovery and configuration persistence.
- [ ] Finish user documentation, troubleshooting, and automated regression coverage.
- [ ] Publish a versioned installation ZIP and release notes.

## Design principles

- Preserve change-only e-paper refresh and avoid scheduled redraws.
- Prioritize responsive touchscreen operation and low overhead on ARMv6 hardware.
- Keep monitor configuration separate from CUPS administration.
- Make potentially destructive or privileged actions optional and explicit.
- Protect private configuration and job information.
