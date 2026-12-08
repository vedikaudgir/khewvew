# KhewVew

KhewVew is a native PySide6 desktop companion. It includes a transparent,
frameless, draggable pet window, system-tray controls, locally persisted hunger,
and aligned 64×64 pixel-art animation frames extracted from the supplied
reference sheet. Frames are rendered with nearest-neighbor scaling.
Regenerate the extracted frames from the local reference sheet with
`.\.venv\Scripts\python.exe tools\extract_reference_assets.py --animation all`.

## Requirements

- Windows 10 or later
- Python 3.12+

## Setup and launch

From the project directory in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m khewvew
```

Alternatively, after installation, run `khewvew`.

Drag KhewVew with the left mouse button; click without dragging to open its
interaction menu. Choose **Feed Spider** to see the spider approach, the
mouth-open teeth pose, the eating pose, and a satisfied expression. Feeding is
always available, reduces hunger, and increases the locally stored spider count.
Hunger starts at 35, rises by one point every 15 minutes (up to 100), and high
hunger triggers the reference sheet's angry expression.

Idle behavior includes reference-frame blinking and looking around, gentle
breathing, a small body bounce, sleeping, and occasional mouth-open expressions.
Close hides KhewVew to the system tray when available. Use the tray menu to show
the pet or quit.
When the pet window is focused, press `1` for idle, `2` for sleepy, `3` for
happy, or `4` for curious.

## Configuration

Settings are read from environment variables at startup:

| Variable | Default | Description |
| --- | --- | --- |
| `KHEWVEW_WINDOW_WIDTH` | `180` | Pet window width in pixels (minimum 96) |
| `KHEWVEW_WINDOW_HEIGHT` | `180` | Pet window height in pixels (minimum 96) |
| `KHEWVEW_LOG_LEVEL` | `INFO` | Python logging level |

Logs and the SQLite pet state are stored under the user's local application-data
directory (`KhewVew/logs/khewvew.log` and `KhewVew/pet_state.sqlite3`).
Activity observation and screenshot capture are not implemented.

## Tests

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest
```
