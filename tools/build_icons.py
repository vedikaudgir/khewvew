from __future__ import annotations

import argparse
import struct
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage


def build_icons(source: Path, output_directory: Path) -> None:
    image = QImage(str(source)).convertToFormat(QImage.Format.Format_ARGB32)
    if image.isNull() or image.width() != image.height():
        raise ValueError(f"Expected a square application icon: {source}")
    output_directory.mkdir(parents=True, exist_ok=True)
    png_data = source.read_bytes()
    _write_windows_icon(png_data, output_directory / "KhewVew.ico")
    _write_macos_iconset(image, output_directory / "KhewVew.iconset")


def _write_windows_icon(png_data: bytes, destination: Path) -> None:
    size = 64
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack(
        "<BBBBHHII",
        size,
        size,
        0,
        0,
        1,
        32,
        len(png_data),
        22,
    )
    destination.write_bytes(header + entry + png_data)


def _write_macos_iconset(image: QImage, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    icon_files = (
        (16, "icon_16x16.png"),
        (32, "icon_16x16@2x.png"),
        (32, "icon_32x32.png"),
        (64, "icon_32x32@2x.png"),
        (128, "icon_128x128.png"),
        (256, "icon_128x128@2x.png"),
        (256, "icon_256x256.png"),
        (512, "icon_256x256@2x.png"),
        (512, "icon_512x512.png"),
        (1024, "icon_512x512@2x.png"),
    )
    for size, name in icon_files:
        resized = image.scaled(
            size,
            size,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        if not resized.save(str(destination / name), "PNG"):
            raise OSError(f"Unable to write application icon: {destination / name}")


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Generate KhewVew app icons.")
    parser.add_argument(
        "--source",
        type=Path,
        default=(
            project_root
            / "src"
            / "khewvew"
            / "assets"
            / "sprites"
            / "idle"
            / "frame_00.png"
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=project_root / "build" / "icons",
    )
    arguments = parser.parse_args()
    build_icons(arguments.source, arguments.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
