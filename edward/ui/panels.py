"""Modern desktop UI cards and panels for EDWARD AI."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


def apply_card_shadow(widget: QWidget) -> None:
    """Apply a subtle, natural desktop drop shadow to a card."""
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(22)
    shadow.setOffset(0, 6)
    shadow.setColor(QColor(2, 6, 16, 120))
    widget.setGraphicsEffect(shadow)


def _card_header(title_text: str, action_text: str | None = None) -> tuple[QHBoxLayout, QPushButton | None]:
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 2)
    title = QLabel(title_text)
    title.setObjectName("PanelTitle")
    row.addWidget(title)
    row.addStretch()
    btn: QPushButton | None = None
    if action_text:
        btn = QPushButton(action_text)
        btn.setObjectName("LinkBtn")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        row.addWidget(btn)
    return row, btn


class SystemPerformancePanel(QFrame):
    """System Status card with CPU, Memory, Disk bars and Network status."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("DashCard")
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)

        header, _ = _card_header("System Status")
        layout.addLayout(header)

        self.cpu_bar = QProgressBar()
        self.cpu_pct = QLabel("--%")
        self.cpu_pct.setObjectName("MetricValue")
        self.ram_bar = QProgressBar()
        self.ram_pct = QLabel("--%")
        self.ram_pct.setObjectName("MetricValue")
        self.disk_bar = QProgressBar()
        self.disk_pct = QLabel("--%")
        self.disk_pct.setObjectName("MetricValue")

        # Backward-compatible aliases
        self.cpu_label = self.cpu_pct
        self.ram_label = self.ram_pct
        self.disk_label = self.disk_pct
        self.battery_label = QLabel("Connected")
        self.clock_label = QLabel("00:00 PM")
        self.clock_label.setObjectName("ClockLabel")
        self.date_label = QLabel("")
        self.date_label.setObjectName("DateLabel")

        for name, bar, val_lbl in (
            ("CPU Usage", self.cpu_bar, self.cpu_pct),
            ("Memory Usage", self.ram_bar, self.ram_pct),
            ("Disk Usage", self.disk_bar, self.disk_pct),
        ):
            top = QHBoxLayout()
            lbl = QLabel(name)
            lbl.setObjectName("MetricLabel")
            top.addWidget(lbl)
            top.addStretch()
            top.addWidget(val_lbl)
            layout.addLayout(top)
            layout.addWidget(bar)

        net_row = QHBoxLayout()
        net_lbl = QLabel("Network")
        net_lbl.setObjectName("MetricLabel")
        self.battery_label.setStyleSheet("color: #22C55E; font-size: 11px; font-weight: 600;")
        net_row.addWidget(net_lbl)
        net_row.addStretch()
        net_row.addWidget(self.battery_label)
        layout.addLayout(net_row)
        layout.addStretch()

    def update_clock(self) -> None:
        now = datetime.now()
        self.clock_label.setText(now.strftime("%I:%M %p"))
        self.date_label.setText(now.strftime("%a, %b %d, %Y"))

    def update_metrics(self, data: dict[str, Any]) -> None:
        cpu = int(round(data.get("cpu_percent", 0)))
        ram = int(round(data.get("ram_percent", 0)))
        disk = int(round(data.get("disk_percent", 0)))

        self.cpu_bar.setValue(max(0, min(100, cpu)))
        self.cpu_pct.setText(f"{cpu}%")
        self.ram_bar.setValue(max(0, min(100, ram)))
        self.ram_pct.setText(f"{ram}%")
        self.disk_bar.setValue(max(0, min(100, disk)))
        self.disk_pct.setText(f"{disk}%")


class ActivityTerminalPanel(QFrame):
    """Live Activity feed card with clean timestamps."""

    view_all_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("DashCard")
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        header, view_btn = _card_header("Live Activity", "View All ->")
        if view_btn is not None:
            view_btn.clicked.connect(self.view_all_requested.emit)
        layout.addLayout(header)

        self.log_list = QListWidget()
        layout.addWidget(self.log_list, 1)

    def log_event(self, text: str) -> None:
        ts = datetime.now().strftime("%H:%M")
        item = QListWidgetItem(f"•  {ts}   {text}")
        self.log_list.insertItem(0, item)
        if self.log_list.count() > 50:
            self.log_list.takeItem(self.log_list.count() - 1)


class AgentsPanel(QFrame):
    """AI Agents 2x2 status card."""

    view_all_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("DashCard")
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header, view_btn = _card_header("AI Agents", "View All ->")
        if view_btn is not None:
            view_btn.clicked.connect(self.view_all_requested.emit)
        layout.addLayout(header)

        grid = QGridLayout()
        grid.setSpacing(8)
        self._status_labels: dict[str, QLabel] = {}

        specs = [
            ("brain", "Brain Engine", "Ready", "#22C55E"),
            ("voice", "Voice Pipeline", "Active", "#38BDF8"),
            ("automation", "Automation", "Idle", "#94A3B8"),
            ("scheduler", "Scheduler", "Active", "#22C55E"),
        ]
        for idx, (key, title, status, color) in enumerate(specs):
            card = QFrame()
            card.setObjectName("SubCard")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(10, 8, 10, 8)
            cl.setSpacing(3)

            name_lbl = QLabel(title)
            name_lbl.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: 600;")
            st_lbl = QLabel(f"● {status}")
            st_lbl.setStyleSheet(f"color: {color}; font-size: 10px;")
            cl.addWidget(name_lbl)
            cl.addWidget(st_lbl)
            self._status_labels[key] = st_lbl
            grid.addWidget(card, idx // 2, idx % 2)

        layout.addLayout(grid)
        layout.addStretch()

    def set_agent_status(self, key: str, text: str, color: str = "#38BDF8") -> None:
        lbl = self._status_labels.get(key)
        if lbl is not None:
            lbl.setText(f"● {text}")
            lbl.setStyleSheet(f"color: {color}; font-size: 10px;")


class TasksCardPanel(QFrame):
    """Today's Tasks interactive checklist card."""

    view_all_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("DashCard")
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        header, view_btn = _card_header("Today's Tasks", "View All ->")
        if view_btn is not None:
            view_btn.clicked.connect(self.view_all_requested.emit)
        layout.addLayout(header)

        self._tasks_box = QVBoxLayout()
        self._tasks_box.setSpacing(6)
        layout.addLayout(self._tasks_box)
        layout.addStretch()

        self.set_tasks(
            [
                ("Review daily workspace updates", True),
                ("Check system health & reminders", False),
                ("Organize active project notes", False),
                ("Wrap up evening focus block", False),
            ]
        )

    def set_tasks(self, items: list[tuple[str, bool]]) -> None:
        while self._tasks_box.count():
            child = self._tasks_box.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        for text, done in items[:4]:
            cb = QCheckBox(text)
            cb.setChecked(done)
            self._tasks_box.addWidget(cb)


class MemoryInsightsPanel(QFrame):
    """Memory Insights summary card."""

    view_details_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("DashCard")
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        header, _ = _card_header("Memory Insights")
        layout.addLayout(header)

        self.summary_label = QLabel("EDWARD remembers your preferences, active context, and recent tasks locally.")
        self.summary_label.setWordWrap(True)
        self.summary_label.setStyleSheet("color: #CBD5E1; font-size: 11px; line-height: 1.4;")
        layout.addWidget(self.summary_label)

        self.meta_label = QLabel("Last updated: just now")
        self.meta_label.setObjectName("SectionMuted")
        layout.addWidget(self.meta_label)
        layout.addStretch()

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.details_btn = QPushButton("View Details ->")
        self.details_btn.setObjectName("SecondaryBtn")
        self.details_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.details_btn.clicked.connect(self.view_details_requested.emit)
        btn_row.addWidget(self.details_btn)
        layout.addLayout(btn_row)

    def update_insight(self, summary: str, meta: str = "Updated just now") -> None:
        self.summary_label.setText(summary)
        self.meta_label.setText(meta)


class QuickCommandsPanel(QFrame):
    """Quick Commands card with one-click prompts."""

    command_triggered = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("DashCard")
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(7)

        header, _ = _card_header("Quick Commands")
        layout.addLayout(header)

        commands = [
            ("Summarize my day", "Give me a quick summary of my tasks and reminders today."),
            ("Check system health", "Check system status and performance"),
            ("Check weather", "What is the weather today?"),
            ("Open YouTube", "Open youtube.com"),
        ]
        for label, prompt in commands:
            btn = QPushButton(f"›  {label}")
            btn.setObjectName("QuickCmdBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, p=prompt: self.command_triggered.emit(p))
            layout.addWidget(btn)
        layout.addStretch()


class NotificationsPanel(QFrame):
    """Reminders, Alerts, and Action Confirmation card."""

    confirmation_decided = Signal(str, bool)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("DashCard")
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        header, _ = _card_header("Reminders & Alerts")
        layout.addLayout(header)

        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget, 1)

        self.confirm_box = QFrame()
        self.confirm_box.setObjectName("SubCard")
        self.confirm_box.setVisible(False)
        c_layout = QVBoxLayout(self.confirm_box)
        c_layout.setContentsMargins(10, 8, 10, 8)
        self.confirm_label = QLabel("")
        self.confirm_label.setWordWrap(True)
        c_layout.addWidget(self.confirm_label)

        btn_row = QHBoxLayout()
        self.approve_btn = QPushButton("Approve")
        self.approve_btn.setObjectName("PrimaryBtn")
        self.deny_btn = QPushButton("Deny")
        self.deny_btn.setObjectName("SecondaryBtn")
        btn_row.addWidget(self.approve_btn)
        btn_row.addWidget(self.deny_btn)
        c_layout.addLayout(btn_row)
        layout.addWidget(self.confirm_box)

        self._active_confirm_id: str | None = None
        self.approve_btn.clicked.connect(lambda: self._decide(True))
        self.deny_btn.clicked.connect(lambda: self._decide(False))

    def add_notification(self, text: str) -> None:
        ts = datetime.now().strftime("%H:%M")
        self.list_widget.insertItem(0, QListWidgetItem(f"{ts}  •  {text}"))

    def show_confirmation(self, conf: dict[str, Any]) -> None:
        self._active_confirm_id = conf.get("id")
        self.confirm_label.setText(f"Confirm {conf.get('action')}: {conf.get('description')}")
        self.confirm_box.setVisible(True)

    def _decide(self, approved: bool) -> None:
        if self._active_confirm_id:
            self.confirmation_decided.emit(self._active_confirm_id, approved)
        self._active_confirm_id = None
        self.confirm_box.setVisible(False)


class ConversationPanel(QFrame):
    """Clean chat transcript card."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("DashCard")
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        header, _ = _card_header("Conversation Transcript")
        layout.addLayout(header)

        self.chat_log = QTextEdit()
        self.chat_log.setObjectName("ChatLog")
        self.chat_log.setReadOnly(True)
        layout.addWidget(self.chat_log)

    def append_message(self, role: str, content: str, source: str = "text") -> None:
        safe = content.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
        if role == "user":
            self.chat_log.append(
                f"<div style='margin:4px 0;'><span style='color:#38BDF8;font-weight:600;'>You ({source})</span><br>"
                f"<span style='color:#F1F5F9;'>{safe}</span></div>"
            )
        else:
            self.chat_log.append(
                f"<div style='margin:4px 0;'><span style='color:#60A5FA;font-weight:600;'>EDWARD</span><br>"
                f"<span style='color:#CBD5E1;'>{safe}</span></div>"
            )


class WorkDetailGlassPanel(QFrame):
    """Floating refined glass window for detailed work & action explanations."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("EDWARD AI — Work Brief & Detail")
        self.resize(480, 400)
        self.setWindowOpacity(0.88)
        self.setObjectName("ExtraGlassPanel")
        self.setStyleSheet(
            """
            QFrame#ExtraGlassPanel {
                background-color: rgba(13, 20, 34, 232);
                border: 1px solid rgba(56, 189, 248, 95);
                border-radius: 14px;
                color: #E2E8F0;
                font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
            }
            QTextEdit#GlassDetailText {
                background-color: rgba(9, 14, 24, 170);
                border: 1px solid rgba(148, 163, 184, 34);
                border-radius: 8px;
                color: #E2E8F0;
                padding: 10px;
                font-size: 12px;
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("Work Brief & Detail")
        title.setObjectName("PanelTitle")
        self.badge = QLabel("Ready")
        self.badge.setStyleSheet(
            "color: #38BDF8; background: rgba(56,189,248,25); border: 1px solid rgba(56,189,248,65); "
            "border-radius: 6px; padding: 2px 8px; font-size: 10px; font-weight: 600;"
        )
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.badge)
        layout.addLayout(header)

        self.detail_view = QTextEdit()
        self.detail_view.setObjectName("GlassDetailText")
        self.detail_view.setReadOnly(True)
        self.detail_view.setHtml(
            "<div style='color:#38BDF8;font-size:13px;font-weight:600;'>Work &amp; Action Details</div>"
            "<div style='color:#CBD5E1;margin-top:6px;'>Detailed explanations of EDWARD's tasks and tool actions appear here.</div>"
        )
        layout.addWidget(self.detail_view, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setObjectName("SecondaryBtn")
        self.clear_btn.clicked.connect(self.detail_view.clear)
        btn_row.addWidget(self.clear_btn)
        layout.addLayout(btn_row)

    def show_work_explanation(self, heading: str, body: str) -> None:
        safe_body = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
        self.badge.setText("Updated")
        self.detail_view.setHtml(
            f"<div style='color:#38BDF8;font-size:13px;font-weight:600;'>{heading}</div>"
            f"<div style='color:#E2E8F0;margin-top:6px;line-height:1.45;'>{safe_body}</div>"
        )
