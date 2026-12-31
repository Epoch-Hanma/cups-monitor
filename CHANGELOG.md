# Changelog

## [0.3.0] — 2026-12-31

- Interactive touchscreen Setup menu: CUPS, Display, Maintenance and About.
- Staged, validated, atomic persistent settings with discard confirmation and v0.2 backward compatibility.
- Explicit local Unix socket support, remote TLS retained, printer discovery across filters.
- Display inversion, startup screen, optional changed-frame rate limit and manual full refresh.
- On-demand connectivity feedback, local service/resource diagnostics, touch targets, monitor restart and preference reset.
- Reject stale results after reconfiguration; skip unnecessary unchanged candidate frame rendering.
- Versioned installation ZIP, SHA-256 checksum, and updated previews.
- Offline tests. Maintainer reports on-device testing complete; detailed results are not recorded here.

## [0.2.0] — public repository edition

### Display and monitoring
- Retain the v0.2 change-only refresh policy: no time-forced daily redraws.
- Immediate visible updates by default, with optional rate limiting.
- System page uses snapshots so timestamps and uptime don't redraw periodically.
- Setup's CHECK CUPS NOW requests a fresh poll without forcing identical pixels.
- Preserve panel sleep and count-based full refresh to reduce ghosting.

### Repository packaging
- Publish a sanitized example config; keep the local config out of version control.
- Hide job names/owners by default in the public example (opt in to display them).
- Add example-only screenshots, offline previews, MIT license and documentation.
- Retain 16 existing tests and add configuration/public-package regression tests.
- Add automated GitHub Actions tests and issue/PR templates.
- Add version reporting via `python3 main.py --version`.

### Validation
- Original v0.2 dashboard, touch navigation and startup service verified on
  Raspberry Pi Zero W v1.1, Raspbian Bullseye and the V4 Touch e-Paper HAT.
- Repository adaptation checked by automated tests and clean-clone preview.
- No other Pi configurations or printer models are asserted to be validated.

## [0.1.0] — original prototype

- Read-only CUPS/IPP polling with timeout and queue discovery.
- Five touchscreen pages, landscape coordinate transform and V4 display adapter.
- Partial and full display refresh, panel sleep, systemd installer and tests.
- Superseded by v0.2's change-only display logic.

The earlier standalone releases predate this public Git history; their local
configuration and private deployment material are not included.
