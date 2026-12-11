# KhewVew

**An interactive pixel-art desktop companion.**

KhewVew is a lightweight desktop pet designed to bring a living, interactive character to your workspace. Built with Python and PySide6, it features animated pixel-art graphics, dynamic moods, interactive behaviours, and desktop activity awareness.

---

## Preview

<img width="1600" height="900" alt="WhatsApp Image 2026-12-11 at 18 49 19 (1)" src="https://github.com/user-attachments/assets/baed80ca-9f15-4151-8084-d97e4ab1e3a3" />
<img width="1600" height="900" alt="WhatsApp Image 2026-12-11 at 18 49 19 (2)" src="https://github.com/user-attachments/assets/c6230d37-f369-4c6d-8e9c-87a72876e6f0" />
<img width="1600" height="900" alt="WhatsApp Image 2026-12-11 at 18 49 19 (3)" src="https://github.com/user-attachments/assets/7f957191-1653-472d-87d9-d13783cbbcd0" />


## Key Features

- **Pixel-Art Animation:** Custom sprite-based animations and character expressions.
- **Mood System:** Dynamic character states such as Happy, Sleepy, and Curious.
- **Interactive Pet Mechanics:** Hunger, feeding, and user interactions.
- **Desktop Widget:** Transparent, draggable, always-on-top interface.
- **Activity Awareness:** Observes active application usage to enable context-aware behaviour.
- **System Tray Integration:** Background execution and convenient application controls.

## Built With

- Python 3.12
- PySide6
- PyWin32
- Custom Pixel-Art Assets

## Getting Started

### Requirements

- Python 3.12+
- Git
- Windows for Windows-specific activity monitoring

### Installation

```bash
git clone https://github.com/YOUR_USERNAME/KhewVew.git
cd KhewVew
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the environment:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Launch the application:

```bash
python main.py
```

## Core Concepts

| Component | Responsibility |
|---|---|
| Character | Rendering, animations, and expressions |
| Mood System | Managing character moods and states |
| Pet Mechanics | Hunger and interaction management |
| Activity Monitoring | Observing active desktop applications |
| Behaviour Logic | Determining character responses |

## Development Roadmap

- [x] Pixel-art character implementation
- [x] Desktop widget integration
- [x] Basic character animations
- [x] Interactive mood system
- [x] Hunger and feeding mechanics
- [ ] Expanded behavioural system
- [ ] Improved activity classification
- [ ] Additional animations and interactions
- [ ] Standalone installer and distribution

## Privacy

KhewVew is designed to observe desktop activity without requiring access to personal document contents. Activity monitoring should remain transparent and limited to the functionality needed by the application.

## Contributing

Contributions and suggestions are welcome. Feel free to open an issue to report bugs, suggest improvements, or discuss new features.

---

**KhewVew** — A little life on your desktop.
