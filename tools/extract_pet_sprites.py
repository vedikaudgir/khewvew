from __future__ import annotations

import argparse
from collections import deque
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPolygon


_CANVAS_SIZE = QSize(64, 64)
_CHARACTER_WIDTH = 56
_BASELINE = 63
_SHEETS = {
    "momo": {
        "source": "MomoDesign.png",
        "background": "checker",
        "columns": ((170, 400), (400, 650), (650, 900), (900, 1150)),
        "rows": (
            ("idle", (0, 118), 4),
            ("blink", (118, 220), 2),
            ("happy", (220, 324), 4),
            ("excited", (324, 426), 4),
            ("curious", (426, 528), 4),
            ("suspicious", (528, 625), 4),
            ("angry", (625, 723), 4),
            ("sleeping", (723, 810), 4),
            ("eating", (810, 904), 2),
            ("shocked", (904, 1004), 3),
        ),
    },
    "bobo": {
        "source": "BoboDesign.png",
        "background": "bobo",
        "columns": ((220, 410), (410, 630), (630, 850), (850, 1070)),
        "rows": (
            ("idle", (0, 130), 4),
            ("blink", (130, 237), 2),
            ("happy", (237, 340), 4),
            ("excited", (340, 445), 4),
            ("curious", (445, 548), 4),
            ("suspicious", (548, 645), 4),
            ("angry", (645, 746), 4),
            ("sleeping", (746, 830), 4),
            ("eating", (830, 920), 2),
            ("shocked", (920, 1026), 4),
        ),
    },
    "yume": {
        "source": "YumeDesign.png",
        "background": "checker",
        "columns": ((185, 385), (385, 601), (601, 813), (813, 1040)),
        "rows": (
            ("idle", (0, 132), 4),
            ("blink", (132, 229), 2),
            ("happy", (229, 337), 4),
            ("excited", (337, 444), 4),
            ("curious", (444, 546), 4),
            ("suspicious", (546, 644), 4),
            ("angry", (644, 740), 4),
            ("sleeping", (740, 822), 4),
            ("shocked", (822, 918), 3),
            ("vanishing", (918, 1024), 4),
        ),
    },
}


def _is_background(color: QColor, background: str) -> bool:
    red, green, blue = color.red(), color.green(), color.blue()
    highest, lowest = max(red, green, blue), min(red, green, blue)
    if background == "bobo":
        return (
            highest <= 5
            or (highest <= 80 and highest - lowest <= 12)
            or (green > red + 3 and green > blue + 3)
        )
    return (highest - lowest <= 16 and lowest >= 180) or highest <= 18


def _remove_sheet_background(image: QImage, background: str) -> None:
    width, height = image.width(), image.height()
    candidates = bytearray(width * height)
    removed = bytearray(width * height)
    queue: deque[int] = deque()

    for y in range(height):
        for x in range(width):
            if _is_background(image.pixelColor(x, y), background):
                candidates[y * width + x] = 1

    def visit(index: int) -> None:
        if candidates[index] and not removed[index]:
            removed[index] = 1
            queue.append(index)

    for x in range(width):
        visit(x)
        visit((height - 1) * width + x)
    for y in range(height):
        visit(y * width)
        visit(y * width + width - 1)

    while queue:
        index = queue.popleft()
        x, y = index % width, index // width
        for next_y in range(max(0, y - 1), min(height, y + 2)):
            for next_x in range(max(0, x - 1), min(width, x + 2)):
                visit(next_y * width + next_x)

    transparent = QColor(0, 0, 0, 0)
    for index, is_background in enumerate(removed):
        if is_background:
            image.setPixelColor(index % width, index // width, transparent)


def _visible_components(
    image: QImage,
) -> list[tuple[list[int], tuple[int, int, int, int]]]:
    width, height = image.width(), image.height()
    visited = bytearray(width * height)
    components: list[tuple[list[int], tuple[int, int, int, int]]] = []

    for start in range(width * height):
        if visited[start]:
            continue
        x, y = start % width, start // width
        if image.pixelColor(x, y).alpha() == 0:
            continue

        stack = [start]
        pixels = [start]
        visited[start] = 1
        min_x = max_x = x
        min_y = max_y = y
        while stack:
            index = stack.pop()
            x, y = index % width, index // width
            min_x, max_x = min(min_x, x), max(max_x, x)
            min_y, max_y = min(min_y, y), max(max_y, y)
            for next_y in range(max(0, y - 1), min(height, y + 2)):
                for next_x in range(max(0, x - 1), min(width, x + 2)):
                    next_index = next_y * width + next_x
                    if visited[next_index]:
                        continue
                    if image.pixelColor(next_x, next_y).alpha() > 0:
                        visited[next_index] = 1
                        stack.append(next_index)
                        pixels.append(next_index)
        components.append(
            (pixels, (min_x, min_y, max_x, max_y))
        )
    return components


def _extract_character(
    sheet: QImage,
    region: tuple[int, int, int, int],
    background: str,
    *,
    recolor_bobo: bool = False,
) -> QImage:
    x0, y0, x1, y1 = region
    frame = sheet.copy(QRect(x0, y0, x1 - x0, y1 - y0)).convertToFormat(
        QImage.Format.Format_ARGB32
    )
    _remove_sheet_background(frame, background)
    components = _visible_components(frame)
    if not components:
        raise ValueError(f"No character pixels found in source region {region}.")

    components.sort(key=lambda item: len(item[0]), reverse=True)
    main_bounds = components[0][1]
    included = [components[0]]
    for component in components[1:]:
        left, top, right, bottom = component[1]
        main_left, main_top, main_right, main_bottom = main_bounds
        horizontal_gap = max(0, main_left - right, left - main_right)
        vertical_gap = max(0, main_top - bottom, top - main_bottom)
        if max(horizontal_gap, vertical_gap) <= 5:
            included.append(component)

    left = min(bounds[0] for _, bounds in included)
    top = min(bounds[1] for _, bounds in included)
    right = max(bounds[2] for _, bounds in included)
    bottom = max(bounds[3] for _, bounds in included)
    character = QImage(
        right - left + 1,
        bottom - top + 1,
        QImage.Format.Format_ARGB32,
    )
    character.fill(Qt.GlobalColor.transparent)
    keep = bytearray(character.width() * character.height())
    for pixels, _ in included:
        for index in pixels:
            source_x, source_y = index % frame.width(), index // frame.width()
            target_x, target_y = source_x - left, source_y - top
            keep[target_y * character.width() + target_x] = 1
            character.setPixelColor(
                target_x,
                target_y,
                frame.pixelColor(source_x, source_y),
            )

    if recolor_bobo:
        _recolor_bobo(character, keep)

    fitted = character.scaled(
        QSize(_CHARACTER_WIDTH, 62),
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )
    canvas = QImage(
        _CANVAS_SIZE,
        QImage.Format.Format_ARGB32_Premultiplied,
    )
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
    painter.drawImage(
        (_CANVAS_SIZE.width() - fitted.width()) // 2,
        _BASELINE - fitted.height(),
        fitted,
    )
    painter.end()
    return canvas


def _recolor_bobo(image: QImage, keep: bytearray) -> None:
    width = image.width()
    for index, included in enumerate(keep):
        if not included:
            continue
        x, y = index % width, index // width
        color = image.pixelColor(x, y)
        hue, saturation, value, alpha = color.getHsv()
        if saturation >= 28 and 225 <= hue <= 310:
            color.setHsv(112, saturation, value, alpha)
            image.setPixelColor(x, y, color)


def _food_sprite(kind: str) -> QImage:
    image = QImage(24, 24, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    outline = QColor("#382c43")
    if kind == "rat":
        painter.setPen(outline)
        painter.setBrush(QColor("#b7b7c8"))
        painter.drawEllipse(QRect(3, 8, 14, 11))
        painter.drawEllipse(QRect(12, 5, 9, 10))
        painter.setBrush(QColor("#f18cae"))
        painter.drawEllipse(QRect(13, 3, 4, 5))
        painter.drawEllipse(QRect(18, 5, 4, 4))
        painter.setPen(QColor("#201929"))
        painter.drawPoint(QPoint(18, 8))
        painter.setPen(QColor("#ed789e"))
        painter.drawPoint(QPoint(21, 10))
        painter.setPen(QColor("#b7b7c8"))
        painter.drawLine(4, 15, 1, 13)
        painter.drawLine(1, 13, 1, 10)
    else:
        painter.setPen(outline)
        painter.setBrush(QColor("#ed5875"))
        painter.drawPolygon(
            QPolygon(
                [
                    QPoint(4, 9),
                    QPoint(8, 6),
                    QPoint(17, 7),
                    QPoint(21, 11),
                    QPoint(19, 17),
                    QPoint(13, 22),
                    QPoint(7, 18),
                    QPoint(4, 13),
                ]
            )
        )
        painter.setPen(QColor("#5f9a52"))
        painter.setBrush(QColor("#78b95f"))
        painter.drawPolygon(
            QPolygon(
                [
                    QPoint(6, 8),
                    QPoint(8, 3),
                    QPoint(11, 6),
                    QPoint(14, 2),
                    QPoint(15, 6),
                    QPoint(19, 5),
                    QPoint(17, 9),
                ]
            )
        )
        painter.setPen(QColor("#ffe6a6"))
        for point in (QPoint(8, 11), QPoint(15, 10), QPoint(11, 16), QPoint(17, 15)):
            painter.drawPoint(point)
    painter.end()
    return image


def extract_sheet(project_root: Path, pet_id: str) -> None:
    sheet_config = _SHEETS[pet_id]
    sheet_path = project_root / "assets" / sheet_config["source"]
    sheet = QImage(str(sheet_path))
    if sheet.isNull():
        raise FileNotFoundError(f"Unable to read sprite sheet: {sheet_path}")

    output_root = (
        project_root / "src" / "khewvew" / "assets" / "pets" / pet_id
    )
    for animation, (top, bottom), frame_count in sheet_config["rows"]:
        output_directory = output_root / "sprites" / animation
        output_directory.mkdir(parents=True, exist_ok=True)
        for index, (left, right) in enumerate(sheet_config["columns"][:frame_count]):
            sprite = _extract_character(
                sheet,
                (left, top, right, bottom),
                sheet_config["background"],
                recolor_bobo=pet_id == "bobo",
            )
            path = output_directory / f"frame_{index:02d}.png"
            if not sprite.save(str(path), "PNG"):
                raise OSError(f"Unable to save sprite frame: {path}")
            print(f"{pet_id}/{animation}/{path.name}")

    if pet_id != "yume":
        kind = "rat" if pet_id == "momo" else "strawberry"
        food_path = output_root / f"{kind}.png"
        if not _food_sprite(kind).save(str(food_path), "PNG"):
            raise OSError(f"Unable to save food sprite: {food_path}")


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Extract aligned, transparent pet sprites from the design sheets."
    )
    parser.add_argument(
        "--pet",
        choices=("all", *_SHEETS),
        default="all",
    )
    arguments = parser.parse_args()
    pet_ids = _SHEETS if arguments.pet == "all" else (arguments.pet,)
    for pet_id in pet_ids:
        extract_sheet(project_root, pet_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
