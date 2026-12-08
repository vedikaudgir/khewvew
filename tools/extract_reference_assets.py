from __future__ import annotations

import argparse
from collections import Counter, deque
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter


_FRAME_REGIONS = {
    "idle": (
        (328, 15, 93, 89),
        (429, 17, 84, 87),
        (516, 19, 79, 85),
        (599, 19, 80, 87),
    ),
    "blink": ((809, 17, 97, 90), (928, 19, 99, 88)),
    "happy": (
        (315, 144, 77, 75),
        (397, 144, 78, 75),
        (479, 144, 77, 75),
        (560, 144, 80, 75),
    ),
    "excited": (
        (750, 147, 71, 70),
        (825, 147, 71, 71),
        (900, 147, 71, 72),
        (975, 147, 71, 72),
    ),
    "curious": (
        (328, 250, 92, 83),
        (429, 253, 90, 80),
        (529, 252, 88, 82),
    ),
    "suspicious": (
        (746, 255, 90, 78),
        (848, 256, 91, 77),
        (951, 256, 90, 77),
    ),
    "sleepy": (
        (328, 366, 88, 78),
        (425, 365, 89, 77),
        (522, 376, 93, 75),
    ),
    "angry": (
        (751, 366, 87, 80),
        (852, 366, 86, 80),
        (952, 366, 88, 80),
    ),
    "eating": (
        (411, 472, 86, 81),
        (501, 476, 110, 81),
        (617, 468, 113, 85),
        (746, 473, 91, 82),
        (853, 479, 91, 80),
        (954, 480, 86, 78),
    ),
    "mouth_open": (
        (323, 595, 82, 81),
        (411, 590, 82, 86),
        (496, 586, 84, 90),
        (583, 594, 82, 82),
    ),
    "shocked": (
        (782, 599, 81, 77),
        (872, 599, 81, 77),
        (962, 599, 81, 77),
    ),
    "spider": ((12, 611, 94, 74),),
}
_CANVAS_SIZE = 64
_CHARACTER_SIZE = 56
_BASELINE = 63
_BACKGROUND_DISTANCE_SQUARED = 62**2


def _border_color(image: QImage) -> tuple[int, int, int]:
    width, height = image.width(), image.height()
    border = (
        [image.pixelColor(x, 0) for x in range(width)]
        + [image.pixelColor(x, height - 1) for x in range(width)]
        + [image.pixelColor(0, y) for y in range(height)]
        + [image.pixelColor(width - 1, y) for y in range(height)]
    )
    color_counts = Counter(
        (color.red(), color.green(), color.blue()) for color in border
    )
    return color_counts.most_common(1)[0][0]


def _remove_border_background(image: QImage) -> None:
    width, height = image.width(), image.height()
    background = _border_color(image)
    removed = bytearray(width * height)
    queue: deque[int] = deque()

    def visit(x: int, y: int) -> None:
        index = y * width + x
        if removed[index]:
            return
        color = image.pixelColor(x, y)
        channels = (color.red(), color.green(), color.blue())
        distance = sum(
            (channels[index] - background[index]) ** 2 for index in range(3)
        )
        if distance <= _BACKGROUND_DISTANCE_SQUARED:
            removed[index] = 1
            queue.append(index)

    for x in range(width):
        visit(x, 0)
        visit(x, height - 1)
    for y in range(height):
        visit(0, y)
        visit(width - 1, y)

    while queue:
        index = queue.popleft()
        x, y = index % width, index // width
        if x > 0:
            visit(x - 1, y)
        if x + 1 < width:
            visit(x + 1, y)
        if y > 0:
            visit(x, y - 1)
        if y + 1 < height:
            visit(x, y + 1)

    transparent = QColor(0, 0, 0, 0)
    for index, is_background in enumerate(removed):
        if is_background:
            image.setPixelColor(index % width, index // width, transparent)


def _largest_component(image: QImage) -> QImage:
    width, height = image.width(), image.height()
    visited = bytearray(width * height)
    largest: list[int] = []
    largest_bounds = (0, 0, 0, 0)

    for start in range(width * height):
        start_x, start_y = start % width, start // width
        if visited[start] or image.pixelColor(start_x, start_y).alpha() == 0:
            continue

        component: list[int] = []
        min_x = max_x = start_x
        min_y = max_y = start_y
        stack = [start]
        visited[start] = 1
        while stack:
            index = stack.pop()
            x, y = index % width, index // width
            component.append(index)
            min_x, max_x = min(min_x, x), max(max_x, x)
            min_y, max_y = min(min_y, y), max(max_y, y)
            for next_y in range(max(0, y - 1), min(height, y + 2)):
                for next_x in range(max(0, x - 1), min(width, x + 2)):
                    next_index = next_y * width + next_x
                    if (
                        not visited[next_index]
                        and image.pixelColor(next_x, next_y).alpha() > 0
                    ):
                        visited[next_index] = 1
                        stack.append(next_index)

        if len(component) > len(largest):
            largest = component
            largest_bounds = (min_x, min_y, max_x, max_y)

    if not largest:
        raise ValueError("The reference frame contains no character pixels.")

    keep = bytearray(width * height)
    for index in largest:
        keep[index] = 1
    transparent = QColor(0, 0, 0, 0)
    for index, keep_pixel in enumerate(keep):
        if not keep_pixel:
            image.setPixelColor(index % width, index // width, transparent)

    left, top, right, bottom = largest_bounds
    return image.copy(left, top, right - left + 1, bottom - top + 1)


def extract_frame(sheet: QImage, region: tuple[int, int, int, int]) -> QImage:
    x, y, width, height = region
    frame = sheet.copy(x, y, width, height).convertToFormat(
        QImage.Format.Format_ARGB32
    )
    if frame.isNull():
        raise ValueError(f"Unable to read reference frame at {region}.")
    _remove_border_background(frame)
    character = _largest_component(frame)

    fitted_width = _CHARACTER_SIZE
    fitted_height = round(
        character.height() * fitted_width / character.width()
    )
    if fitted_height > _BASELINE:
        raise ValueError(
            f"Frame height {fitted_height} exceeds the 64px canvas baseline."
        )
    fitted = character.scaled(
        fitted_width,
        fitted_height,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )

    canvas = QImage(
        _CANVAS_SIZE,
        _CANVAS_SIZE,
        QImage.Format.Format_ARGB32_Premultiplied,
    )
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.drawImage(
        (_CANVAS_SIZE - fitted.width()) // 2,
        _BASELINE - fitted.height(),
        fitted,
    )
    painter.end()
    return canvas


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Extract aligned, transparent pixel-art character frames."
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=project_root / "assets" / "reference" / "khewvew_pixel_reference.png",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=project_root / "src" / "khewvew" / "assets" / "sprites",
    )
    parser.add_argument(
        "--animation",
        choices=("all", *tuple(_FRAME_REGIONS)),
        default="idle",
        help="Animation group to extract, or all groups. Defaults to idle.",
    )
    arguments = parser.parse_args()

    sheet = QImage(str(arguments.source))
    if sheet.isNull():
        raise FileNotFoundError(f"Unable to load reference sheet: {arguments.source}")
    animations = (
        _FRAME_REGIONS
        if arguments.animation == "all"
        else {arguments.animation: _FRAME_REGIONS[arguments.animation]}
    )
    for animation, regions in animations.items():
        output_directory = arguments.output / animation
        output_directory.mkdir(parents=True, exist_ok=True)
        for index, region in enumerate(regions):
            sprite = extract_frame(sheet, region)
            output_path = output_directory / f"frame_{index:02d}.png"
            if not sprite.save(str(output_path), "PNG"):
                raise OSError(f"Unable to save sprite frame: {output_path}")
            print(f"{animation}/{output_path.name}: {region} -> {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
