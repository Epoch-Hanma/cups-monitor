# Architecture

```mermaid
flowchart LR
    Server[CUPS server] -->|Encrypted IPP queries| Query[cups_query.py]
    Query -->|JSON snapshot| Poll[Poller thread]
    Poll --> View[UI / View]
    Touch[GT1151 touch input] --> View
    View --> Compare[Compare 1-bit bitmap]
    Compare -->|Pixels differ| Driver[Waveshare V4 adapter]
    Driver --> Panel[250 × 122 display]
    Compare -->|Identical| Skip[Skip hardware refresh]
```

## Modules

| File | Role |
|---|---|
| `main.py` | CLI, polling thread, hard query deadline, UI event loop |
| `cups_query.py` | Read-only PyCUPS requests, normalized JSON responses |
| `settings.py` | Config validation |
| `hardware.py` | Adapter for TP_lib V4 and GT1151, touch transform and panel sleep |
| `ui.py` | Monochrome Pillow rendering and touch hit boxes |
| `sample_data.py` | Synthetic preview data |
| `tests/` | Offline regression tests with mock hardware and CUPS |

The subprocess deadline isolates blocking libcups requests from the GUI. Each
completed query publishes a new generation and the view renders a candidate
frame. The event loop compares bitmap bytes before touching the panel. An
optional rate limit defers transmission of changed frames, but never makes
an identical frame eligible for hardware redraw. Touch navigation is immediate.
The view and driver are separate to make mock testing possible.

## Power and display behavior

Receiving CUPS snapshots, system snapshot collection and touch polling do
not by themselves trigger the display. Upon inactivity, the panel is put into
deep sleep using its controller command without closing the shared I²C/GPIO
resources used by GT1151. A future changed frame wakes/reinitializes it.
Full refresh count-based thresholds prevent unbounded partial refreshes.

The display is configured for one monitor process in one checkout. Stop any
other display demo or installed monitor before testing a second copy.
