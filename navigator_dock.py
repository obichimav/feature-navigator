from qgis.PyQt.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox, QGroupBox, QProgressBar
)
from qgis.PyQt.QtCore import Qt


class NavigatorDockWidget(QDockWidget):
    def __init__(self, parent=None):
        super().__init__("Feature Navigator", parent)
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)

        container = QWidget()
        layout = QVBoxLayout(container)

        # --- Layer selection ---
        layer_group = QGroupBox("Layer Setup")
        layer_layout = QVBoxLayout(layer_group)

        layer_layout.addWidget(QLabel("QAQC Layer (to review):"))
        self.combo_qaqc = QComboBox()
        layer_layout.addWidget(self.combo_qaqc)

        layer_layout.addWidget(QLabel("Main Layer (merge target):"))
        self.combo_main = QComboBox()
        layer_layout.addWidget(self.combo_main)

        self.btn_load = QPushButton("Load / Reload")
        layer_layout.addWidget(self.btn_load)
        layout.addWidget(layer_group)

        # --- Status ---
        self.info_label = QLabel("No layer loaded")
        layout.addWidget(self.info_label)

        self.progress = QProgressBar()
        self.progress.setTextVisible(True)
        layout.addWidget(self.progress)

        # --- Navigation ---
        nav_layout = QHBoxLayout()
        self.btn_prev = QPushButton("\u2190 Prev")
        self.btn_next = QPushButton("Next \u2192")
        nav_layout.addWidget(self.btn_prev)
        nav_layout.addWidget(self.btn_next)
        layout.addLayout(nav_layout)

        # --- Actions ---
        action_layout = QHBoxLayout()
        self.btn_delete = QPushButton("Delete Current")
        self.btn_undo = QPushButton("Undo Delete")
        action_layout.addWidget(self.btn_delete)
        action_layout.addWidget(self.btn_undo)
        layout.addLayout(action_layout)

        # --- Finalize ---
        self.btn_done = QPushButton("\u2713 Done \u2014 Merge to Main")
        self.btn_done.setStyleSheet(
            "QPushButton { background-color: #4CAF50; color: white; "
            "font-weight: bold; padding: 6px; }"
        )
        layout.addWidget(self.btn_done)

        layout.addStretch()
        self.setWidget(container)
