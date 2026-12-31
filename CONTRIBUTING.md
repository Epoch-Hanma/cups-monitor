# Contributing

1. Fork the repository and create a descriptive branch.
2. Install the development dependencies and DejaVu fonts as described in README.
3. Run `python -m unittest discover -s tests -v`.
4. Generate sample previews when modifying layouts. Do not use screenshots of
   private printer queues; use synthetic data from `sample_data.py`.
5. Check shell scripts with `bash -n install.sh uninstall.sh` and maintain
   compatibility with Python 3.9 and the distribution's Pillow package.
6. Open a focused pull request with a summary, test results, and hardware
   details for hardware-specific changes.

Keep CUPS operations read-only. Do not add jobs, administrative actions,
credentials, high-frequency refresh loops, or unsupported hardware claims
without discussing the change first.

Do not commit local configuration, print documents, usernames, IP addresses,
printer serial numbers, certificates or unredacted CUPS logs. Contributions
to this repository use the project's MIT license.

## Test hardware changes

Mock tests are necessary but are not a substitute for testing the real display.
Describe board revision, OS, Waveshare driver version, HAT revision, CUPS
version, touch calibration, sleep/wake behavior and restart recovery.
