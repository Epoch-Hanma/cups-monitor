# Security and privacy

CUPS Monitor is a read-only application and uses PyCUPS with encryption
required. Server identity and certificate trust are managed by libcups; TLS
encryption alone is not proof of independently verified server identity.
Configure a trusted certificate and appropriate CUPS client trust. Do not
disable certificate validation as a troubleshooting shortcut.

Run under the normal, least-privileged Pi account with only the hardware
access groups required for GPIO, SPI and I²C. Do not grant printer
administrator access solely for monitoring. Do not expose CUPS to the public
Internet; use an appropriately controlled network.

- Configure CUPS access according to the existing server's policies.
- The public example hides document names and job owners by default.
- Keep `config.ini`, logs, system details, IP addresses and private captures
  out of public reports.
- A powered-off e-paper display retains its last visible image; consider
  whether private job information might persist on a shared device.
- This project has not undergone an independent security audit.

For a suspected vulnerability, use GitHub's private vulnerability reporting
if enabled by the repository maintainer, or contact the maintainer privately.
Please avoid including credentials, certificates, private documents or IP
addresses in a public issue.
