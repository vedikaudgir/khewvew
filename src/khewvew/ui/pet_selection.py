from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from khewvew.pets import PET_REGISTRY


class PetSelectionDialog(QDialog):
    def __init__(
        self,
        selected_pet_id: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.selected_pet_id = selected_pet_id
        self.setWindowTitle("Choose Your Pet")
        self.setModal(True)
        self.setFixedSize(352, 402)
        self.setStyleSheet(
            """
            QDialog {
                background: #fff8f1;
                color: #49364f;
            }
            QLabel#heading {
                color: #49364f;
                font-size: 19px;
                font-weight: 700;
            }
            QLabel#subtitle {
                color: #806b84;
                font-size: 11px;
            }
            QToolButton {
                background: #fffdf9;
                border: 2px solid #eadce9;
                border-radius: 12px;
                color: #49364f;
                font-size: 12px;
                font-weight: 600;
                padding: 8px;
            }
            QToolButton:hover {
                background: #fff0f8;
                border-color: #d69bc9;
            }
            QToolButton[selected="true"] {
                background: #f7eafd;
                border-color: #a879c0;
            }
            QPushButton {
                background: #eee1f2;
                border: 1px solid #d5c1dc;
                border-radius: 8px;
                color: #49364f;
                padding: 6px 18px;
            }
            QPushButton:hover {
                background: #e4d0eb;
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(8)
        heading = QLabel("Choose Your Pet")
        heading.setObjectName("heading")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle = QLabel("Pick a little friend for your desktop")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(heading)
        layout.addWidget(subtitle)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        assets_directory = Path(__file__).resolve().parent.parent / "assets"
        for index, pet in enumerate(PET_REGISTRY.values()):
            frame_path = (
                assets_directory
                / pet.sprite_directory
                / "idle"
                / "frame_00.png"
            )
            preview = QPixmap(str(frame_path))
            if preview.isNull():
                raise OSError(f"Unable to load pet preview: {frame_path}")
            preview = preview.scaled(
                QSize(82, 82),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
            button = QToolButton()
            button.setText(pet.name)
            button.setIcon(QIcon(preview))
            button.setIconSize(QSize(82, 82))
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setFixedSize(148, 124)
            button.setProperty(
                "selected",
                pet.pet_id == selected_pet_id,
            )
            button.clicked.connect(
                lambda checked=False, selected=pet.pet_id: self._select_pet(selected)
            )
            grid.addWidget(button, index // 2, index % 2)
        layout.addLayout(grid)

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.reject)
        layout.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignCenter)

    def _select_pet(self, pet_id: str) -> None:
        self.selected_pet_id = pet_id
        self.accept()
