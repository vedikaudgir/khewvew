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

## Activity intelligence

On Windows, KhewVew locally observes the foreground application, executable,
window title, application-switch frequency, system idle duration, and time of
day. It does not capture screenshots, keystrokes, passwords, or typed content,
and does not upload activity data. Activity records and trained model artifacts
are stored locally in `KhewVew/activity.sqlite3` and `KhewVew/models/`.

Click KhewVew and open **Activity observation** to see its status, pause or
resume monitoring, and correct the latest prediction to **PRODUCTIVE**,
**DISTRACTION**, or **NEUTRAL**. Window titles are used only to derive minimized
features; raw titles are not stored. Application and executable names are
retained as local session context, but are not model inputs. Only explicit user
corrections become training labels; unconfirmed predictions are never used as
labels.

The initial Random Forest requires at least eight user-labelled sessions,
examples from at least two categories, and sufficient examples for a stratified
validation split before training. Until then, or when confidence is low, the
prediction remains **UNKNOWN**. Trained model versions and validation accuracy,
precision, recall, and F1 are stored locally. Activity reactions are independent
of hunger and feeding.

## Tests

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest
```
