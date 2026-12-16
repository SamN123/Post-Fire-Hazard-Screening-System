# PySide6 desktop interface

from __future__ import annotations

import re
import sys
import uuid
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import mysql.connector

from src.controller import execute_analysis
from src.app_config import (
    load_database_settings,
    save_database_settings,
)

from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import (
    QColor, QDesktopServices, QFont,
    QPainter, QPainterPath, QPixmap
)
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog,
    QFormLayout, QFrame, QGraphicsScene, QGraphicsView,
    QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMainWindow, QMessageBox,
    QProgressBar, QPushButton, QSpinBox, QSplitter,
    QStackedWidget, QStatusBar, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from src.database import (
    add_client,
    add_wildfire,
    authenticate_client,
    connect_database,
    delete_analysis,
    get_analyses,
    get_wildfires,
    test_database_connection,
)



ROOT = Path(__file__).resolve().parent.parent
OUTPUT_MAPS = {
    "Hotspot Location": "hotspot_map_smooth.png",
    "Burn Severity": "burn_severity_map.png",
    "Terrain Slope": "slope_map.png",
}

STYLE = """
* { font-family: 'Segoe UI'; font-size: 12px; color: #263b39; }
QMainWindow, QWidget#mainBody, QStackedWidget { background: #f4f5f2; }
QFrame#topbar { background: #263e39; border: none; }
QFrame#topbar QLabel { color: #f3f7f3; }
QFrame#sidebar { background: #e2e7e1; border-right: 1px solid #bbc7bf; }
QFrame#paper { background: #ffffff; border: 1px solid #d3dcd5; border-radius: 3px; }
QFrame#softPanel { background: #ebefeb; border: 1px solid #ced7cf; border-radius: 3px; }
QFrame#workPanel { background: #f8f9f6; border: 1px solid #d1dad3; border-radius: 3px; }
QLabel#muted { color: #687a70; }
QLabel#eyebrow { color: #61766a; font-size: 10px; font-weight: 600; }
QLabel#heading { color: #203b32; font-size: 17px; font-weight: 600; }
QLabel#section { color: #263e36; font-size: 13px; font-weight: 600; }
QLabel#metricValue { color: #203a32; font-size: 15px; font-weight: 600; }
QLabel#metricName { color: #687b70; font-size: 10px; }
QPushButton { background: #ffffff; border: 1px solid #b9c8be; border-radius: 3px;
    padding: 7px 13px; min-height: 20px; }
QPushButton:hover { background: #e7eee8; border-color: #7e9a88; }
QPushButton:disabled { background: #e9ece9; border-color: #d3d9d4; color: #9ba59c; }
QPushButton#primary { background: #315c47; color: #ffffff; border: 1px solid #315c47; font-weight: 600; }
QPushButton#primary:hover { background: #254e3a; }
QPushButton#primary:disabled { background: #aebbb1; border-color: #aebbb1; }
QPushButton#nav { background: transparent; border: 0; border-radius: 2px; padding: 11px 13px;
    text-align: left; font-weight: 500; }
QPushButton#nav:checked { background: #c3d6c8; color: #214d37; font-weight: 600; }
QPushButton#nav:hover:!checked { background: #d5dfd6; }
QLineEdit, QComboBox, QSpinBox { background: #fff; border: 1px solid #b9c9bd;
    border-radius: 3px; min-height: 25px; padding: 4px 7px; selection-background-color: #7fa38b; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border: 1px solid #457257; }
QTableWidget { background: #ffffff; border: 1px solid #cbd6cd; gridline-color: #e2e9e2;
    alternate-background-color: #f4f7f3; selection-background-color: #d0e1d3;
    selection-color: #203b31; }
QHeaderView::section { background: #e9eee8; border: 0; border-right: 1px solid #d2dcd3;
    border-bottom: 1px solid #c1cfc3; padding: 7px; font-weight: 600; }
QTabWidget::pane { border: 1px solid #c9d5cb; background: #f7f9f6; }
QTabBar::tab { background: #e2e9e2; border: 1px solid #c6d0c7;
    padding: 9px 19px; margin-right: 2px; }
QTabBar::tab:selected { background: #ffffff; border-bottom: 2px solid #37664c; font-weight: 600; }
QProgressBar { border: 1px solid #c3d0c5; background: #e5eae5; height: 13px; text-align: center; }
QProgressBar::chunk { background: #467859; }
QStatusBar { background: #e2e7e1; border-top: 1px solid #c2d0c4; }
QGraphicsView { background: #e1e7e1; border: 0; }
"""


def text_label(text: str, kind: str | None = None, wrap: bool = False) -> QLabel:
    label = QLabel(str(text))
    if kind:
        label.setObjectName(kind)
    label.setWordWrap(wrap)
    return label


def row_layout(*widgets, stretch=False, gap=8) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(gap)
    for widget in widgets:
        layout.addWidget(widget, 1 if stretch else 0)
    return layout


def paper_panel() -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("paper")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(12)
    return frame, layout


def pretty_number(value, suffix="", digits=2):
    if value is None:
        return "—"
    try:
        return f"{float(value):,.{digits}f}{suffix}"
    except (ValueError, TypeError):
        return "—"


def wildfire_title(fire: dict | None) -> str:
    if not fire:
        return "Unknown wildfire"
    name = fire.get("fire_name") or "Unnamed wildfire"
    year = fire.get("fire_year")
    return f"{name} · {year}" if year else str(name)


class ContourStrip(QWidget):
    """Subtle survey-map contour accent; decorative, not geographic data."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(95)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor("#b7c9ba"))
        w, h = self.width(), self.height()
        for i in range(8):
            path = QPainterPath()
            path.moveTo(-15, h * (0.38 + i * 0.072))
            path.cubicTo(w * 0.12, h * (0.12 + i * 0.055), w * 0.48, h * (0.90 + i * 0.04),
                             w + 25, h * (0.28 + i * 0.10))
            painter.drawPath(path)
        painter.end()


class EntryDialog(QDialog):
    """Register a client or a wildfire without leaving the workspace."""

    def __init__(self, title, fields, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(390)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(13)
        layout.addWidget(text_label(title, "heading"))
        form = QFormLayout()
        form.setSpacing(11)
        self.controls = {}
        for key, title, kind in fields:
            control = QSpinBox() if kind == "year" else QLineEdit()
            if kind == "year":
                control.setRange(1800, datetime.now().year + 1)
                control.setValue(datetime.now().year)
            control.setMinimumWidth(220)
            form.addRow(f"{title}:", control)
            self.controls[key] = control
        layout.addLayout(form)
        buttons = row_layout(gap=9)
        buttons.addStretch()
        cancel = QPushButton("Cancel")
        confirm = QPushButton("Save")
        confirm.setObjectName("primary")
        cancel.clicked.connect(self.reject)
        confirm.clicked.connect(self._check)
        buttons.addWidget(cancel)
        buttons.addWidget(confirm)
        layout.addLayout(buttons)

    def _check(self):
        if any(isinstance(c, QLineEdit) and not c.text().strip()
               for c in self.controls.values()):
            QMessageBox.warning(self, "Missing information", "Please complete every field.")
            return
        self.accept()

    def values(self):
        return {k: (v.value() if isinstance(v, QSpinBox) else v.text().strip())
                for k, v in self.controls.items()}


class MapView(QGraphicsView):
    """Zoomable/pannable viewer for the pipeline's saved PNG maps."""

    def __init__(self):
        super().__init__()
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self._fit_mode = True
        self._has_image = False
        self.setMinimumHeight(300)

    def set_image(self, image_path: Path):
        self._scene.clear()
        self.resetTransform()
        self._fit_mode = True
        self._has_image = False
        if image_path.is_file():
            pixmap = QPixmap(str(image_path))
            if not pixmap.isNull():
                self._scene.addPixmap(pixmap)
                self._scene.setSceneRect(0, 0, pixmap.width(), pixmap.height())
                self._has_image = True
                self.fit_image()
                return
        self._scene.addText(f"Saved map unavailable\n{image_path.name}")
        self._scene.setSceneRect(self._scene.itemsBoundingRect())

    def fit_image(self):
        if self._has_image:
            self._fit_mode = True
            self.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def zoom(self, factor: float):
        if self._has_image:
            self._fit_mode = False
            self.scale(factor, factor)

    def wheelEvent(self, event):
        if self._has_image:
            self.zoom(1.15 if event.angleDelta().y() > 0 else 1 / 1.15)
        else:
            super().wheelEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._fit_mode:
            self.fit_image()



class AnalysisThread(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, config: dict):
        super().__init__()
        self.config = config

    def run(self):
        try:
            results = execute_analysis(
                client_id=self.config["client_id"],
                wildfire_id=self.config["wildfire_id"],
                wildfire_file=self.config["burn_path"],
                elevation_file=self.config["elevation_path"],
                output_dir=self.config["output_dir"],
                wildfire_name=self.config["wildfire_name"],
            )
            self.succeeded.emit(results)

        except Exception as exc:
            self.failed.emit(
                f"{type(exc).__name__}: {exc}"
            )



class DatabaseSetupPage(QWidget):
    """Administrator only MySQL connection setup."""

    def __init__(self, app):
        super().__init__()
        self.app = app

        outer = QVBoxLayout(self)
        outer.setContentsMargins(60, 55, 60, 55)
        outer.setSpacing(15)

        outer.addWidget(text_label("DATABASE SETUP", "eyebrow"))
        outer.addWidget(text_label("Configure MySQL connection", "heading"))

        panel, layout = paper_panel()
        panel.setMaximumWidth(620)

        form = QFormLayout()

        try:
            saved = load_database_settings()
        except Exception:
            saved = {}

        self.host = QLineEdit(saved.get("host", "localhost"))
        self.user = QLineEdit(saved.get("user", "root"))
        self.database = QLineEdit(saved.get("database", "senior_design"))

        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(int(saved.get("port", 3306)))

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)

        form.addRow("Host:", self.host)
        form.addRow("Port:", self.port)
        form.addRow("MySQL user:", self.user)
        form.addRow("Database:", self.database)
        form.addRow("MySQL password:", self.password)

        layout.addLayout(form)

        button = QPushButton("Test and save connection")
        button.setObjectName("primary")
        button.clicked.connect(self.save)

        layout.addWidget(button)
        outer.addWidget(panel)
        outer.addStretch()

    def save(self):
        settings = {
            "host": self.host.text().strip(),
            "port": self.port.value(),
            "user": self.user.text().strip(),
            "database": self.database.text().strip(),
        }

        password = self.password.text()

        if not all((
            settings["host"],
            settings["user"],
            settings["database"],
            password
        )):
            QMessageBox.warning(
                self, "Missing information",
                "Complete all connection fields."
            )
            return

        try:
            test_database_connection(settings, password)
            save_database_settings(settings, password)
        except Exception as exc:
            QMessageBox.critical(
                self, "Connection failed", str(exc)
            )
            return

        self.password.clear()

        QMessageBox.information(
            self, "Connection saved",
            "MySQL configuration saved."
        )

        self.app.database_configured()


class ClientAccessPage(QWidget):
    """Combined client sign in and registration screen."""

    def __init__(self, app):
        super().__init__()
        self.app = app

        outer = QVBoxLayout(self)
        outer.setContentsMargins(60, 55, 60, 55)
        outer.setSpacing(15)

        outer.addWidget(text_label("CLIENT ACCESS", "eyebrow"))
        outer.addWidget(text_label("Sign in or register", "heading"))

        panel, layout = paper_panel()
        panel.setMaximumWidth(620)

        self.tabs = QTabWidget()
        self.tabs.addTab(self.make_login(), "Sign in")
        self.tabs.addTab(self.make_registration(), "Register")

        layout.addWidget(self.tabs)
        outer.addWidget(panel)

        self.error_label = text_label("", "muted", True)
        outer.addWidget(self.error_label)
        outer.addStretch()

    def make_login(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()

        self.login_email = QLineEdit()
        self.login_password = QLineEdit()
        self.login_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.login_password.returnPressed.connect(self.sign_in)

        form.addRow("Email:", self.login_email)
        form.addRow("Password:", self.login_password)
        layout.addLayout(form)

        button = QPushButton("Sign in")
        button.setObjectName("primary")
        button.clicked.connect(self.sign_in)

        layout.addWidget(button)
        return page

    def make_registration(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()

        self.registration = {}

        for key, label in (
            ("first_name", "First name"),
            ("last_name", "Last name"),
            ("organization", "Organization"),
            ("email", "Email")
        ):
            field = QLineEdit()
            self.registration[key] = field
            form.addRow(label + ":", field)

        self.new_password = QLineEdit()
        self.confirm_password = QLineEdit()

        for field in (self.new_password, self.confirm_password):
            field.setEchoMode(QLineEdit.EchoMode.Password)

        form.addRow("Password:", self.new_password)
        form.addRow("Confirm password:", self.confirm_password)
        layout.addLayout(form)

        layout.addWidget(
            text_label("Use 10–256 characters.", "muted")
        )

        button = QPushButton("Create account")
        button.setObjectName("primary")
        button.clicked.connect(self.register)

        layout.addWidget(button)
        return page

    def clear_passwords(self):
        self.login_password.clear()
        self.new_password.clear()
        self.confirm_password.clear()

    def sign_in(self):
        email = self.login_email.text().strip()
        password = self.login_password.text()

        if not email or not password:
            QMessageBox.warning(
                self, "Missing information",
                "Enter your email and password."
            )
            return

        try:
            client = self.app.db_call(
                authenticate_client, email, password
            )
        except Exception:
            QMessageBox.critical(
                self, "Sign in unavailable",
                "Cannot connect to the database."
            )
            return

        self.login_password.clear()

        if client is None:
            QMessageBox.warning(
                self, "Sign in failed",
                "Incorrect email or password."
            )
            return

        self.app.start_client_session(client)

    def register(self):
        values = {
            key: field.text().strip()
            for key, field in self.registration.items()
        }
        password = self.new_password.text()

        if not all(values.values()):
            QMessageBox.warning(
                self, "Missing information",
                "Please complete every field."
            )
            return

        if not re.fullmatch(
            r"[^\s@]+@[^\s@]+\.[^\s@]+",
            values["email"]
        ):
            QMessageBox.warning(
                self, "Invalid email",
                "Enter a valid email address."
            )
            return

        if not 10 <= len(password) <= 256:
            QMessageBox.warning(
                self, "Invalid password",
                "Password must contain 10–256 characters."
            )
            return

        if password != self.confirm_password.text():
            QMessageBox.warning(
                self, "Passwords differ",
                "Both passwords must match."
            )
            return

        try:
            self.app.db_call(
                add_client, **values, password=password
            )

            client = self.app.db_call(
                authenticate_client,
                values["email"],
                password
            )

        except mysql.connector.IntegrityError as exc:
            message = (
                "That email is already registered."
                if exc.errno == 1062
                else "Could not create the account."
            )
            QMessageBox.warning(
                self, "Registration failed", message
            )
            return

        except Exception:
            QMessageBox.critical(
                self, "Registration failed",
                "Could not create the account."
            )
            return

        self.clear_passwords()

        for field in self.registration.values():
            field.clear()

        self.login_email.setText(values["email"])
        self.tabs.setCurrentIndex(0)

        QMessageBox.information(
            self,
            "Account created",
            "Registration successful. Please sign in."
        )


class WorkspacePage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 23, 26, 22)
        outer.setSpacing(16)
        outer.addWidget(text_label("WORKSPACE / HOME", "eyebrow"))
        self.hello = text_label("Your workspace", "heading")
        outer.addWidget(self.hello)
        outer.addWidget(text_label("Start a new analysis or open work already saved to your profile.", "muted"))
        actions = QHBoxLayout()
        actions.setSpacing(12)
        for title, detail, callback in (
            ("+  New wildfire analysis", "Choose a wildfire and geographic input files", app.new_analysis),
            ("↗  Open previous results", "Search and reopen saved maps and statistics", app.show_history),
        ):
            frame, layout = paper_panel()
            name = text_label(title, "section")
            detail_label = text_label(detail, "muted", True)
            action = QPushButton("Open  →")
            action.clicked.connect(callback)
            layout.addWidget(name)
            layout.addWidget(detail_label)
            layout.addStretch()
            layout.addWidget(action, alignment=Qt.AlignmentFlag.AlignRight)
            actions.addWidget(frame, 1)
        outer.addLayout(actions)
        recent_toolbar = row_layout(gap=9)
        recent_toolbar.addWidget(text_label("RECENT ANALYSES", "eyebrow"))
        recent_toolbar.addStretch()

        delete_button = QPushButton("Delete selected")
        delete_button.clicked.connect(self.delete_selected)
        recent_toolbar.addWidget(delete_button)

        outer.addLayout(recent_toolbar)
        self.recent = QTableWidget(0, 4)
        self.recent.setHorizontalHeaderLabels(["Wildfire", "Date processed", "Status", "Hotspot area (ac)"])
        self.recent.setAlternatingRowColors(True)
        self.recent.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.recent.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.recent.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.recent.setShowGrid(False)
        self.recent.verticalHeader().setVisible(False)
        self.recent.verticalHeader().setDefaultSectionSize(37)
        self.recent.horizontalHeader().setStretchLastSection(True)
        self.recent.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.recent.cellDoubleClicked.connect(self.open_recent)
        outer.addWidget(self.recent, 1)
        hint = text_label("Double-click a completed analysis to open its maps.", "muted")
        outer.addWidget(hint)

    def refresh(self, records, fires, client):
        self.hello.setText(f"Workspace  /  {client['first_name']} {client['last_name']}")
        self._recent_records = records[:8]
        self.recent.setRowCount(len(self._recent_records))
        for row, rec in enumerate(self._recent_records):
            fire = fires.get(rec.get("wildfire_id"), {})
            when = rec.get("analysis_date")
            fields = [
                wildfire_title(fire),
                when.strftime("%b %d, %Y · %I:%M %p") if hasattr(when, "strftime") else str(when or "—"),
                rec.get("status") or "Unknown",
                pretty_number(rec.get("hotspot_acres")),
            ]
            for col, value in enumerate(fields):
                item = QTableWidgetItem(str(value))
                self.recent.setItem(row, col, item)
        self.recent.setVisible(bool(records))
        hint = self.layout().itemAt(self.layout().count() - 1).widget()
        hint.setText("Double-click a completed analysis to open its maps." if records else
                     "No analyses yet. Choose New wildfire analysis to create the first one.")

    def open_recent(self, row, _col):
        if 0 <= row < len(self._recent_records):
            self.app.open_result(self._recent_records[row])

    def delete_selected(self):
        row = self.recent.currentRow()

        if row < 0 or row >= len(self._recent_records):
            QMessageBox.information(
                self, "Select an analysis",
                "Select an analysis to delete."
            )
            return

        self.app.delete_saved_analysis(self._recent_records[row])    

class WizardPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.step_index = 0
        self.running = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 23, 26, 22)
        outer.setSpacing(14)
        outer.addWidget(text_label("NEW ANALYSIS / STUDY SETUP", "eyebrow"))
        outer.addWidget(text_label("New wildfire analysis", "heading"))
        outer.addWidget(text_label("Follow the three steps below. Results are saved to this profile automatically.", "muted"))
        stages = row_layout(gap=6)
        self.stage_labels = []
        for caption in ("01   Choose wildfire", "02   Geographic data", "03   Review & run"):
            lab = QLabel(caption)
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lab.setMinimumHeight(37)
            stages.addWidget(lab, 1)
            self.stage_labels.append(lab)
        outer.addLayout(stages)
        self.stack = QStackedWidget()
        self._build_choose()
        self._build_inputs()
        self._build_review()
        outer.addWidget(self.stack, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # The current pipeline does not report a percentage.
        self.progress.hide()
        outer.addWidget(self.progress)
        self.progress_note = text_label("", "muted")
        self.progress_note.hide()
        outer.addWidget(self.progress_note)
        nav = row_layout(gap=9)
        self.back = QPushButton("←  Back")
        self.back.clicked.connect(self.go_back)
        nav.addWidget(self.back)
        nav.addStretch()
        self.next = QPushButton("Continue  →")
        self.next.setObjectName("primary")
        self.next.clicked.connect(self.advance)
        nav.addWidget(self.next)
        outer.addLayout(nav)
        self.goto_step(0)

    def _page(self, eyebrow, heading, note):
        frame, layout = paper_panel()
        layout.setSpacing(15)
        layout.addWidget(text_label(eyebrow, "eyebrow"))
        layout.addWidget(text_label(heading, "section"))
        layout.addWidget(text_label(note, "muted", True))
        self.stack.addWidget(frame)
        return layout

    def _build_choose(self):
        layout = self._page("STEP 01 / WILDFIRE", "Choose the wildfire",
                            "Select a registered fire or add a new one. Your client profile is already selected for this session.")
        layout.addWidget(text_label("Wildfire"))
        self.fire_combo = QComboBox()
        self.fire_combo.currentIndexChanged.connect(self._fire_changed)
        layout.addWidget(self.fire_combo)
        self.add_fire_button = QPushButton("+  Register new wildfire")
        self.add_fire_button.clicked.connect(self.register_wildfire)
        layout.addWidget(self.add_fire_button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()

    def _build_inputs(self):
        layout = self._page("STEP 02 / INPUTS", "Select geographic data",
                            "Choose the classified burn severity map and elevation data. Existing local files are suggested when available.")
        layout.addWidget(text_label("Burn severity map  ·  classified GeoTIFF"))
        self.burn_input = QLineEdit()
        self.burn_input.setPlaceholderText("Choose a classified burn severity .tif file")
        self.burn_browse = QPushButton("Browse…")
        self.burn_browse.clicked.connect(lambda: self.browse(self.burn_input))
        layout.addLayout(row_layout(self.burn_input, self.burn_browse))
        layout.addWidget(text_label("Elevation data  ·  GeoTIFF"))
        self.elevation_input = QLineEdit()
        self.elevation_input.setPlaceholderText("Choose an elevation .tif file")
        self.elevation_browse = QPushButton("Browse…")
        self.elevation_browse.clicked.connect(lambda: self.browse(self.elevation_input))
        layout.addLayout(row_layout(self.elevation_input, self.elevation_browse))
        box = QFrame()
        box.setObjectName("softPanel")
        bl = QVBoxLayout(box)
        bl.addWidget(text_label("Files are checked during processing. The two datasets must cover the same location.", "muted", True))
        layout.addWidget(box)
        layout.addStretch()

    def _build_review(self):
        layout = self._page("STEP 03 / CONFIRMATION", "Review and run",
                            "Check the selected files. The analysis creates its own results folder, so previous runs are preserved.")
        self.review_text = text_label("", wrap=True)
        self.review_text.setTextFormat(Qt.TextFormat.PlainText)
        self.review_text.setStyleSheet("font-family: 'Consolas'; font-size: 12px; line-height: 1.5;")
        layout.addWidget(self.review_text)
        note = QFrame()
        note.setObjectName("softPanel")
        nl = QVBoxLayout(note)
        nl.addWidget(text_label("METHOD  /  FIXED PARAMETERS", "eyebrow"))
        nl.addWidget(text_label("Burn classes 3 and 4  •  Slope threshold 23°", wrap=True))
        nl.addWidget(text_label("Processing runs in the background. Keep this application open until it finishes.", "muted", True))
        layout.addWidget(note)
        layout.addStretch()

    def reload_fires(self, selected_id=None):
        self.fire_combo.blockSignals(True)
        self.fire_combo.clear()
        for fire in self.app.wildfire_rows:
            self.fire_combo.addItem(wildfire_title(fire), fire)
        if selected_id is not None:
            idx = self.fire_combo.findData(selected_id, role=Qt.ItemDataRole.UserRole)
            if idx >= 0:
                self.fire_combo.setCurrentIndex(idx)
            else:
                for i in range(self.fire_combo.count()):
                    if self.fire_combo.itemData(i).get("wildfire_id") == selected_id:
                        self.fire_combo.setCurrentIndex(i)
                        break
        self.fire_combo.blockSignals(False)
        self._fire_changed()

    def _fire_changed(self):
        fire = self.fire_combo.currentData()
        if not fire:
            return
        # Only auto-select files when a unique matching local folder exists.
        self.burn_input.clear()
        name = str(fire.get("fire_name", "")).strip().lower()
        year = str(fire.get("fire_year", "")).strip()
        candidates = [p for p in (ROOT / "Wildfires").glob("*") if p.is_dir() and
                      p.name.lower() == f"{name}_{year}".replace(" ", "_")]
        if len(candidates) == 1:
            files = list(candidates[0].rglob("*dnbr6.tif"))
            if len(files) == 1:
                self.burn_input.setText(str(files[0]))
        dem_files = list((ROOT / "Elevation").rglob("*.tif")) if (ROOT / "Elevation").exists() else []
        if len(dem_files) == 1 and not self.elevation_input.text():
            self.elevation_input.setText(str(dem_files[0]))

    def register_wildfire(self):
        dialog = EntryDialog("Register wildfire", [
            ("fire_name", "Fire name", "str"),
            ("fire_year", "Year", "year"),
            ("location", "Location", "str"),
        ], self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            fire_id = self.app.db_call(add_wildfire, **dialog.values())
            self.app.reload_wildfires()
            self.reload_fires(fire_id)
        except Exception as exc:
            QMessageBox.critical(self, "Cannot register wildfire", str(exc))

    def browse(self, target: QLineEdit):
        starting = target.text() or str(ROOT)
        chosen, _ = QFileDialog.getOpenFileName(self, "Select GeoTIFF", starting,
                                                "GeoTIFF (*.tif *.tiff);;All files (*)")
        if chosen:
            target.setText(chosen)

    def goto_step(self, index):
        self.step_index = index
        self.stack.setCurrentIndex(index)
        for n, label in enumerate(self.stage_labels):
            active = n == index
            done = n < index
            bg = "#315c47" if active else ("#d7e7d9" if done else "#e7ece7")
            fg = "#ffffff" if active else "#365443" if done else "#6a7e72"
            label.setStyleSheet(f"background:{bg}; color:{fg}; border:1px solid #ccd6cc; font-weight:{'600' if active else '400'};")
        self.back.setEnabled(index > 0 and not self.running)
        self.next.setText("Run analysis" if index == 2 else "Continue  →")
        self.next.setEnabled(not self.running)
        if index == 2:
            self.update_review()

    def reset(self):
        if self.running:
            return
        self.progress.hide()
        self.progress_note.hide()
        self.elevation_input.clear()
        self.burn_input.clear()
        self.reload_fires()
        self.goto_step(0)

    def go_back(self):
        if not self.running and self.step_index > 0:
            self.goto_step(self.step_index - 1)

    def advance(self):
        if self.running:
            return
        if self.step_index == 0:
            if not self.fire_combo.currentData():
                QMessageBox.warning(self, "No wildfire selected", "Register or select a wildfire first.")
                return
            self.goto_step(1)
        elif self.step_index == 1:
            if not self.validate_inputs():
                return
            self.goto_step(2)
        else:
            self.app.launch_analysis()

    def validate_inputs(self):
        for label, value in (("Burn severity", self.burn_input.text()),
                             ("Elevation", self.elevation_input.text())):
            path = Path(value.strip())
            if not path.is_file() or path.suffix.lower() not in (".tif", ".tiff"):
                QMessageBox.warning(self, "Check input files", f"Choose an existing GeoTIFF for {label.lower()}.")
                return False
        return True

    def update_review(self):
        fire = self.fire_combo.currentData()
        name = wildfire_title(fire)
        self.review_text.setText(
            f"WILDFIRE          {name}\n\n"
            f"BURN SEVERITY     {self.burn_input.text().strip()}\n\n"
            f"ELEVATION         {self.elevation_input.text().strip()}\n\n"
            f"SAVE LOCATION     {ROOT / 'Results' / 'Fieldstation'} / [unique run folder]"
        )

    def set_running(self, value: bool):
        self.running = value
        self.fire_combo.setEnabled(not value)
        self.add_fire_button.setEnabled(not value)
        self.burn_input.setEnabled(not value)
        self.elevation_input.setEnabled(not value)
        self.burn_browse.setEnabled(not value)
        self.elevation_browse.setEnabled(not value)
        self.back.setEnabled(not value and self.step_index > 0)
        self.next.setEnabled(not value)
        self.progress.setVisible(value)
        self.progress_note.setVisible(value)
        self.progress_note.setText(
            "Processing terrain and generating maps. The interface stays responsive; keep the application open."
            if value else "")


class HistoryPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.records = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 23, 26, 22)
        outer.setSpacing(13)
        outer.addWidget(text_label("MY RESULTS / SAVED ANALYSES", "eyebrow"))
        outer.addWidget(text_label("Previous results", "heading"))
        outer.addWidget(text_label("Search completed or failed runs from your current local test profile.", "muted"))
        toolbar = row_layout(gap=10)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by wildfire, year, or analysis ID")
        self.search.textChanged.connect(self.apply_filter)
        toolbar.addWidget(self.search, 1)
        self.status = QComboBox()
        self.status.addItems(["All statuses", "Completed", "Pending", "Failed"])
        self.status.currentIndexChanged.connect(self.apply_filter)
        toolbar.addWidget(self.status)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.app.refresh_data)
        toolbar.addWidget(refresh)
        outer.addLayout(toolbar)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "Wildfire", "Analysis ID", "Date processed", "Status", "Hotspot area (ac)", "Coverage",
        ])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSortingEnabled(True)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.cellDoubleClicked.connect(self.open_selected)
        outer.addWidget(self.table, 1)
        actions = row_layout(gap=9)
        actions.addWidget(text_label("Double-click a row to inspect its saved details.", "muted"))
        actions.addStretch()
        delete_button = QPushButton("Delete selected")
        delete_button.clicked.connect(self.delete_selected)
        actions.addWidget(delete_button)
        open_button = QPushButton("Open selected  →")
        open_button.setObjectName("primary")
        open_button.clicked.connect(self.open_selected)
        actions.addWidget(open_button)
        outer.addLayout(actions)

    def refresh(self, records, fires):
        self.records = records
        self.fires = fires
        self.apply_filter()

    def apply_filter(self, *_):
        term = self.search.text().strip().lower()
        status = self.status.currentText()
        filtered = []
        for rec in self.records:
            fire = self.fires.get(rec.get("wildfire_id"), {})
            corpus = f"{fire.get('fire_name', '')} {fire.get('fire_year', '')} {rec.get('analysis_id', '')}".lower()
            if (term and term not in corpus) or (status != "All statuses" and rec.get("status") != status):
                continue
            filtered.append(rec)
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(filtered))
        for i, rec in enumerate(filtered):
            fire = self.fires.get(rec.get("wildfire_id"), {})
            stamp = rec.get("analysis_date")
            fields = [
                wildfire_title(fire),
                str(rec.get("analysis_id", "")),
                stamp.strftime("%Y-%m-%d  %H:%M") if hasattr(stamp, "strftime") else str(stamp or ""),
                rec.get("status") or "—",
                pretty_number(rec.get("hotspot_acres")),
                pretty_number(rec.get("hotspot_percentage"), "%"),
            ]
            for col, value in enumerate(fields):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.ItemDataRole.UserRole, rec["analysis_id"])
                self.table.setItem(i, col, item)
        self.table.setSortingEnabled(True)

    def open_selected(self, *_):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select an analysis", "Choose a row from the table first.")
            return
        item = self.table.item(row, 0)
        if item is None:
            return
        analysis_id = item.data(Qt.ItemDataRole.UserRole)
        for rec in self.records:
            if rec["analysis_id"] == analysis_id:
                self.app.open_result(rec)
                return
            
    def delete_selected(self):
        row = self.table.currentRow()

        if row < 0:
            QMessageBox.information(
                self, "Select an analysis",
                "Select an analysis to delete."
            )
            return

        item = self.table.item(row, 0)
        if item is None:
            return

        analysis_id = item.data(Qt.ItemDataRole.UserRole)

        for rec in self.records:
            if rec["analysis_id"] == analysis_id:
                self.app.delete_saved_analysis(rec)
                return                            

    
class ResultsPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.output_dir = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 18, 22, 16)
        outer.setSpacing(10)
        outer.addWidget(text_label("RESULTS / GEOGRAPHIC VIEW", "eyebrow"))
        header = row_layout(gap=8)
        self.heading = text_label("Analysis results", "heading")
        header.addWidget(self.heading, 1)
        back = QPushButton("←  My Results")
        back.clicked.connect(app.show_history)
        header.addWidget(back)
        self.folder_button = QPushButton("Open saved files")
        self.folder_button.clicked.connect(self.open_folder)
        header.addWidget(self.folder_button)
        outer.addLayout(header)
        self.subtitle = text_label("", "muted")
        outer.addWidget(self.subtitle)
        split = QSplitter(Qt.Orientation.Horizontal)
        left, left_layout = paper_panel()
        left_layout.setContentsMargins(7, 7, 7, 7)
        toolbar = row_layout(gap=6)
        toolbar.addWidget(text_label("MAP VIEW", "eyebrow"))
        toolbar.addStretch()
        zoom_in = QPushButton("+")
        zoom_out = QPushButton("−")
        fit = QPushButton("Fit map")
        for button in (zoom_in, zoom_out):
            button.setFixedWidth(38)
        zoom_in.clicked.connect(lambda: self.active_map().zoom(1.2))
        zoom_out.clicked.connect(lambda: self.active_map().zoom(1 / 1.2))
        fit.clicked.connect(lambda: self.active_map().fit_image())
        toolbar.addWidget(zoom_in)
        toolbar.addWidget(zoom_out)
        toolbar.addWidget(fit)
        left_layout.addLayout(toolbar)
        self.tabs = QTabWidget()
        self.map_views = {}
        for label in OUTPUT_MAPS:
            viewer = MapView()
            self.map_views[label] = viewer
            self.tabs.addTab(viewer, label)
        left_layout.addWidget(self.tabs, 1)
        left_layout.addWidget(text_label("Scroll to zoom  ·  Drag to pan  ·  Fit map restores the full image", "muted"))
        split.addWidget(left)
        right = QFrame()
        right.setObjectName("workPanel")
        right.setMinimumWidth(248)
        right.setMaximumWidth(325)
        details = QVBoxLayout(right)
        details.setContentsMargins(15, 15, 15, 15)
        details.setSpacing(11)
        details.addWidget(text_label("ANALYSIS SUMMARY", "eyebrow"))
        self.status_label = text_label("", "section")
        details.addWidget(self.status_label)
        details.addSpacing(5)
        self.metrics = {}
        metrics_list = [
            ("hotspot_acres", "Hotspot area", " acres"),
            ("hotspot_percentage", "Study area flagged", "%"),
            ("cluster_count", "Hotspot groups", ""),
            ("analyzed_acres", "Analyzed area", " acres"),
            ("average_hotspot_slope", "Average hotspot slope", "°"),
            ("maximum_hotspot_slope", "Maximum hotspot slope", "°"),
            ("largest_cluster_acres", "Largest hotspot group", " acres"),
        ]
        for key, caption, suffix in metrics_list:
            details.addWidget(text_label(caption, "metricName"))
            val = text_label("—", "metricValue")
            details.addWidget(val)
            self.metrics[key] = (val, suffix)
        details.addStretch()
        details.addWidget(text_label("Maps are saved images from this analysis, not editable raster layers.", "muted", True))
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 0)
        split.setSizes([950, 260])
        outer.addWidget(split, 1)

    def active_map(self):
        return self.tabs.currentWidget()

    def show_record(self, rec, fire):
        self.heading.setText(wildfire_title(fire))
        status = rec.get("status", "Unknown")
        self.status_label.setText(str(status))
        self.subtitle.setText(f"Analysis #{rec.get('analysis_id', '—')}  /  {rec.get('analysis_date', '—')}")
        directory = rec.get("output_directory")
        self.output_dir = Path(directory) if directory else None
        if self.output_dir and not self.output_dir.is_absolute():
            self.output_dir = ROOT / self.output_dir
        self.folder_button.setEnabled(bool(self.output_dir and self.output_dir.is_dir()))
        for label, filename in OUTPUT_MAPS.items():
            path = (self.output_dir / filename) if self.output_dir else Path("not_saved") / filename
            self.map_views[label].set_image(path)
        self.tabs.setCurrentIndex(0)
        for key, (label, suffix) in self.metrics.items():
            digits = 0 if key == "cluster_count" else 2
            label.setText(pretty_number(rec.get(key), suffix=suffix, digits=digits))

    def open_folder(self):
        if self.output_dir and self.output_dir.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.output_dir)))
        else:
            QMessageBox.warning(self, "Saved folder missing", "The saved output folder is no longer available.")


class AccountPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 23, 26, 22)
        outer.setSpacing(14)
        outer.addWidget(text_label("ACCOUNT", "eyebrow"))
        outer.addWidget(text_label("Account details", "heading"))
        panel, layout = paper_panel()
        self.identity = text_label("", "section")
        self.org = text_label("")
        self.email = text_label("")
        layout.addWidget(self.identity)
        layout.addWidget(self.org)
        layout.addWidget(self.email)
        logout = QPushButton("Log out")
        logout.clicked.connect(app.end_session)
        layout.addWidget(logout, alignment=Qt.AlignmentFlag.AlignLeft)
        panel.setMaximumWidth(650)
        outer.addWidget(panel)
        outer.addStretch()

    def refresh(self, client):
        self.identity.setText(f"{client['first_name']} {client['last_name']}")
        self.org.setText(f"Organization: {client['organization']}")
        self.email.setText(f"Email: {client['email']}")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sequoia Fieldstation | Wildfire Analysis")
        self.resize(1440, 870)
        self.setMinimumSize(1100, 710)
        self.setStyleSheet(STYLE)
        self.client = None
        self.wildfire_rows = []
        self.fires_by_id = {}
        self.analysis_rows = []
        self.worker = None
        body = QWidget()
        body.setObjectName("mainBody")
        self.setCentralWidget(body)
        main = QVBoxLayout(body)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        header = QFrame()
        header.setObjectName("topbar")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(20, 10, 20, 10)
        brand = text_label("SEQUOIA   /   FIELDSTATION")
        brand.setStyleSheet("font-weight: 700; font-size: 13px; letter-spacing: 1px; color:#f3f7f3;")
        hl.addWidget(brand)
        hl.addWidget(text_label("  WILDFIRE ANALYSIS"))
        hl.addStretch()
        self.user_info = text_label("Not signed in")
        hl.addWidget(self.user_info)
        main.addWidget(header)
        frame = QWidget()
        workspace = QHBoxLayout(frame)
        workspace.setContentsMargins(0, 0, 0, 0)
        workspace.setSpacing(0)
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(184)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(11, 22, 11, 14)
        sidebar_layout.setSpacing(7)
        sidebar_layout.addWidget(text_label("NAVIGATION", "eyebrow"))
        self.nav_buttons = {}
        for key, name in (
            ("home", "Workspace"),
            ("new", "New Analysis"),
            ("history", "My Results"),
            ("account", "Account"),
        ):
            button = QPushButton(name)
            button.setObjectName("nav")
            button.setCheckable(True)
            button.clicked.connect(lambda checked, page=key: self.navigate(page))
            sidebar_layout.addWidget(button)
            self.nav_buttons[key] = button
        sidebar_layout.addStretch()
        sidebar_layout.addWidget(ContourStrip())
        sidebar_layout.addWidget(text_label("LOCAL ANALYSIS WORKSPACE", "eyebrow"))
        workspace.addWidget(self.sidebar)
        self.stack = QStackedWidget()
        workspace.addWidget(self.stack, 1)
        main.addWidget(frame, 1)
        
        self.pages = {
            "dbsetup": DatabaseSetupPage(self),
            "login": ClientAccessPage(self),
            "home": WorkspacePage(self),
            "new": WizardPage(self),
            "history": HistoryPage(self),
            "results": ResultsPage(self),
            "account": AccountPage(self),
        }

        for page in self.pages.values():
            self.stack.addWidget(page)

        self.setStatusBar(QStatusBar())
        self.sidebar.hide()

        if "--configure-db" in sys.argv:
            self.navigate("dbsetup")
        else:
            self.initialize_startup()


    def show_status(self, text):
        self.statusBar().showMessage(text)

    
    def db_call(self, func, *args, **kwargs):
        connection = connect_database()
        try:
            return func(connection, *args, **kwargs)
        finally:
            connection.close()

    def initialize_startup(self):
        try:
            connection = connect_database()
            connection.close()
        except Exception:
            self.navigate("dbsetup")
            self.show_status("Administrator database setup required")
            return
        self.navigate("login")
        self.show_status("Database ready")

    def database_configured(self):
        self.pages["login"].error_label.clear()
        self.navigate("login")
        self.show_status("Database ready")

    def reload_wildfires(self):
        self.wildfire_rows = self.db_call(get_wildfires)
        self.fires_by_id = {
            f["wildfire_id"]: f for f in self.wildfire_rows
        }

    def start_client_session(self, client):
        try:
            self.reload_wildfires()
        except Exception:
            QMessageBox.critical(
                self, "Sign in unavailable",
                "Could not load wildfire records."
            )
            return

        self.client = client
        self.sidebar.show()
        self.user_info.setText(
            f"{client['first_name']} {client['last_name']}"
        )
        self.pages["account"].refresh(client)
        self.pages["new"].reload_fires()
        self.refresh_data()
        self.navigate("home")
        self.show_status("Signed in")

    def end_session(self):
        if self.worker is not None and self.worker.isRunning():
            QMessageBox.information(
                self, "Analysis running",
                "Finish the analysis before logging out."
            )
            return

        self.client = None
        self.analysis_rows = []
        self.user_info.setText("Not signed in")
        self.sidebar.hide()

        login = self.pages["login"]
        login.clear_passwords()
        login.tabs.setCurrentIndex(0)

        self.pages["new"].burn_input.clear()
        self.pages["new"].elevation_input.clear()
        self.pages["history"].refresh([], {})
        self.pages["home"].recent.setRowCount(0)

        self.navigate("login")
        self.show_status("Signed out")

    def navigate(self, key):
        if key not in ("dbsetup", "login") and self.client is None:
            return

        self.stack.setCurrentWidget(self.pages[key])
        for name, button in self.nav_buttons.items():
            button.setChecked(
                name == key or
                (key == "results" and name == "history")
            )
        if key == "history" and self.client:
            self.refresh_data()

    def refresh_data(self):
        if not self.client:
            return

        try:
            self.reload_wildfires()
            self.analysis_rows = self.db_call(
                get_analyses, self.client["client_id"]
            )
            self.pages["home"].refresh(
                self.analysis_rows, self.fires_by_id, self.client
            )
            self.pages["history"].refresh(
                self.analysis_rows, self.fires_by_id
            )
            self.show_status(
                f"Loaded {len(self.analysis_rows)} saved analyses"
            )
        except Exception as exc:
            QMessageBox.warning(
                self, "Could not refresh records", str(exc)
            )

    def delete_saved_analysis(self, rec):
        if not self.client:
            return

        if self.worker is not None and self.worker.isRunning():
            QMessageBox.information(
                self, "Analysis running",
                "Wait for the current analysis to finish."
            )
            return

        if rec.get("status") == "Pending":
            QMessageBox.information(
                self, "Analysis pending",
                "Pending analyses cannot be deleted."
            )
            return

        analysis_id = rec["analysis_id"]
        fire = self.fires_by_id.get(rec.get("wildfire_id"), {})
        name = wildfire_title(fire)

        answer = QMessageBox.question(
            self,
            "Delete saved analysis",
            f"Delete analysis #{analysis_id} for {name}?\n\n"
            "The analysis record will be removed from MySQL.\n"
            "Generated GIS files will remain on your computer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            deleted = self.db_call(
                delete_analysis,
                analysis_id,
                self.client["client_id"]
            )

        except Exception as exc:
            QMessageBox.critical(
                self, "Delete failed",
                f"Could not delete the analysis:\n{exc}"
            )
            return

        self.refresh_data()

        if not deleted:
            QMessageBox.warning(
                self, "Analysis not found",
                "This analysis could not be deleted."
            )
            return

        self.show_status(
            f"Analysis #{analysis_id} deleted. GIS files retained."
        )

    def new_analysis(self):
        self.pages["new"].reset()
        self.navigate("new")

    def show_history(self):
        self.navigate("history")

    def launch_analysis(self):
        if not self.client:
            QMessageBox.warning(self, "Sign in required", "Please sign in first.")
            return
        wizard = self.pages["new"]
        if self.worker is not None and self.worker.isRunning():
            QMessageBox.information(self, "Already processing", "An analysis is already running.")
            return
        if not wizard.validate_inputs():
            wizard.goto_step(1)
            return
        fire = wizard.fire_combo.currentData()
        if not fire:
            return
        name = str(fire["fire_name"]).strip()
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_") or "Wildfire"
        unique = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
        output = ROOT / "Results" / "Fieldstation" / f"{safe_name}_{unique}"
        config = {
            "client_id": self.client["client_id"],
            "wildfire_id": fire["wildfire_id"],
            "wildfire_name": name,
            "burn_path": str(Path(wizard.burn_input.text().strip()).resolve()),
            "elevation_path": str(Path(wizard.elevation_input.text().strip()).resolve()),
            "output_dir": str(output),
        }
        wizard.set_running(True)
        self.worker = AnalysisThread(config)
        self.worker.succeeded.connect(self.analysis_success)
        self.worker.failed.connect(self.analysis_error)
        self.worker.finished.connect(self.analysis_thread_finished)
        self.worker.start()
        self.show_status(f"Processing {name} · Keep application open")

    def analysis_success(self, result):
        self.pages["new"].set_running(False)
        self.refresh_data()
        matching = next((r for r in self.analysis_rows if r["analysis_id"] == result["analysis_id"]), None)
        if matching:
            self.open_result(matching)
        else:
            # Fall back to the controller's result if the database can't be re-queried.
            stats = result["statistics"]
            synthetic = {
                "analysis_id": result["analysis_id"],
                "status": "Completed",
                "analysis_date": datetime.now(),
                "output_directory": result["output_dir"],
                "hotspot_percentage": stats.get("hotspot_percent"),
                **{k: v for k, v in stats.items() if k != "hotspot_percent"},
            }
            self.pages["results"].show_record(synthetic, {"fire_name": result["wildfire_name"]})
            self.navigate("results")
        self.show_status(f"Analysis #{result['analysis_id']} completed · Results saved")

    def analysis_error(self, message):
        self.pages["new"].set_running(False)
        self.refresh_data()
        self.show_status("Analysis failed · Check the message and retry")
        QMessageBox.critical(self, "Analysis failed", message)

    def analysis_thread_finished(self):
        if self.worker:
            self.worker.deleteLater()
            self.worker = None

    def open_result(self, rec):
        self.pages["results"].show_record(rec, self.fires_by_id.get(rec.get("wildfire_id")))
        self.navigate("results")

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            QMessageBox.warning(self, "Analysis in progress",
                                "Please keep this window open until processing finishes.")
            event.ignore()
        else:
            event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Sequoia Fieldstation")
    app.setStyle("Fusion")
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
