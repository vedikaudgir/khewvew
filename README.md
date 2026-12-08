# KhewVew

KhewVew is a native PySide6 desktop companion. This initial foundation includes
a transparent, frameless, draggable pet window, a temporary painted character,
system-tray controls, environment-based settings, and rotating local logs.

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

The pet can be dragged with the left mouse button. Close hides it to the system
tray when a tray is available. Use the tray menu to show the pet or quit.

## Configuration

Settings are read from environment variables at startup:

| Variable | Default | Description |
| --- | --- | --- |
| `KHEWVEW_WINDOW_WIDTH` | `180` | Pet window width in pixels (minimum 96) |
| `KHEWVEW_WINDOW_HEIGHT` | `180` | Pet window height in pixels (minimum 96) |
| `KHEWVEW_LOG_LEVEL` | `INFO` | Python logging level |

Logs are written under the user's local application-data directory in
`KhewVew/logs/khewvew.log`, with size-based rotation. No activity observation
or screenshot capture is implemented in this milestone.

## Tests

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest
```
