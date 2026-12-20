# KhewVew

**An interactive pixel-art desktop companion for Windows and macOS.**

KhewVew is built with Python and PySide6. It features a transparent, draggable
desktop pet, animated moods, food interactions, activity awareness, and four
selectable pets: KhewVew, Momo, Bobo, and Piku (formerly Yume).

## Features

- Animated pixel-art pets with moods, idle behaviours, and interactions.
- Persistent pet selection and local pet state.
- A frameless, transparent, always-on-top desktop widget.
- Windows system-tray controls and a native macOS menu-bar status item.
- Optional foreground application and window-title observation.
- Local productivity/distraction classification based only on explicit user
  corrections; the app does not take screenshots or record keystrokes.

## Install a release

Download a platform-matched build from
[GitHub Releases](https://github.com/vedikaudgir/khewvew/releases):

- **Windows:** `KhewVew-Setup-<version>.exe`. Run the installer and launch
  KhewVew from the Start menu or desktop shortcut.
- **Apple Silicon Mac:** `KhewVew-macos-arm64.zip`.
- **Intel Mac:** `KhewVew-macos-x86_64.zip`.

The packaged macOS app requires macOS 13 or later.
For either Mac build, unzip the archive and drag `KhewVew.app` into
`/Applications`. Open KhewVew from Applications. Python is not required for
packaged builds.

The macOS builds are currently unsigned and not notarized. macOS may warn that
the app is from an unidentified developer. Only if you trust the downloaded
release, open it with Control-click > **Open**, or use **System Settings >
Privacy & Security > Open Anyway** after the first blocked launch. This project
does not purchase or use an Apple Developer certificate or paid notarization
service. Signing and notarization are required for a seamless Gatekeeper launch
from the internet; distributing that way requires an Apple Developer ID signing
identity and Apple's notarization service.

## Run from source

Python 3.12 or newer is required.

### Windows

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m khewvew
```

### macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m khewvew
```

On macOS, KhewVew uses the Cocoa foreground-application API and Core Graphics
window metadata. No Accessibility or Screen Recording permission is requested
for basic tracking. macOS may omit a window title for some applications; in that
case KhewVew continues tracking the application and leaves the title blank. It
does not try to bypass privacy controls. Activity data and models are stored
locally under `~/Library/Application Support/KhewVew`.

Windows activity observation uses PyWin32. If observation cannot be initialized
or the operating system does not provide the requested metadata, the pet and
other features continue to work and observation is marked unavailable.

## Build and test

Run the test suite with:

```bash
python -m pip install -e ".[dev,packaging]"
python -m pytest
```

The Windows release workflow builds and smoke-tests the existing per-user
installer. On a native Mac, build one architecture at a time:

```bash
bash scripts/build_macos.sh arm64
# or, on an Intel Mac:
bash scripts/build_macos.sh x86_64
```

The macOS build creates and smoke-tests a `.app` bundle and packages it as a
zip. Apple Silicon and Intel use separate native runners so each bundle contains
matching Python and native dependencies.

## Local data and privacy

Pet state, selected pet, activity observations, and trained models are stored
locally. Window titles are used transiently to derive activity features; raw
titles and screenshots are not persisted. Only explicit user corrections are
used to train the productivity classifier. Activity observation can be paused
from the pet's interaction menu.

## Project layout

| Component | Responsibility |
|---|---|
| `khewvew.ui` | Shared pet widget, animations, selection, and controls |
| `khewvew.activity` | Platform-neutral observation, classification, and storage |
| `khewvew.platforms` | Windows/macOS OS adapters and native window behavior |
| `khewvew.storage` | Persistent pet settings and state |
