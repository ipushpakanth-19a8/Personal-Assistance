"""Modern dark navy & charcoal desktop theme for EDWARD AI."""

EDWARD_QSS = """
QMainWindow, QWidget#RootWidget {
    background-color: #090E18;
    color: #E2E8F0;
    font-family: "Segoe UI Variable", "Segoe UI", "Inter", sans-serif;
    font-size: 12px;
}

QFrame#Sidebar {
    background-color: #0B111E;
    border-right: 1px solid rgba(148, 163, 184, 28);
}

QFrame#TopBar {
    background-color: rgba(13, 20, 34, 220);
    border-bottom: 1px solid rgba(148, 163, 184, 24);
}

QFrame#GlassPanel, QFrame#DashCard {
    background-color: rgba(16, 24, 40, 225);
    border: 1px solid rgba(148, 163, 184, 34);
    border-radius: 12px;
}

QFrame#SubCard {
    background-color: rgba(22, 33, 54, 180);
    border: 1px solid rgba(148, 163, 184, 26);
    border-radius: 9px;
}

QFrame#VoiceSidebarCard {
    background-color: rgba(16, 25, 43, 210);
    border: 1px solid rgba(56, 189, 248, 42);
    border-radius: 12px;
}

QFrame#ExtraGlassPanel {
    background-color: rgba(13, 20, 34, 225);
    border: 1px solid rgba(56, 189, 248, 90);
    border-radius: 14px;
}

QTextEdit#GlassDetailText {
    background-color: rgba(9, 14, 24, 165);
    border: 1px solid rgba(148, 163, 184, 32);
    border-radius: 8px;
    color: #E2E8F0;
    padding: 10px;
    font-size: 12px;
}

QLabel#PanelTitle {
    color: #F1F5F9;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.2px;
}

QLabel#SectionMuted {
    color: #64748B;
    font-size: 11px;
    font-weight: 500;
}

QLabel#HeaderTitle {
    color: #F8FAFC;
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 2.5px;
}

QLabel#HeaderSubtitle {
    color: #64748B;
    font-size: 10px;
}

QLabel#GreetingTitle {
    color: #F8FAFC;
    font-size: 21px;
    font-weight: 600;
}

QLabel#GreetingSub {
    color: #94A3B8;
    font-size: 12px;
}

QLabel#ClockLabel {
    color: #F1F5F9;
    font-size: 14px;
    font-weight: 600;
}

QLabel#DateLabel {
    color: #64748B;
    font-size: 10px;
}

QLabel#MetricLabel {
    color: #94A3B8;
    font-size: 11px;
}

QLabel#MetricValue {
    color: #E2E8F0;
    font-size: 11px;
    font-weight: 600;
}

QPushButton#NavButton {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    color: #94A3B8;
    font-size: 12px;
    font-weight: 500;
    text-align: left;
    padding: 8px 12px;
}

QPushButton#NavButton:hover {
    background-color: rgba(30, 41, 59, 150);
    color: #E2E8F0;
}

QPushButton#NavButton:checked {
    background-color: rgba(56, 189, 248, 32);
    border: 1px solid rgba(56, 189, 248, 72);
    color: #F8FAFC;
    font-weight: 600;
}

QPushButton#ActionTile {
    background-color: rgba(20, 30, 48, 210);
    border: 1px solid rgba(148, 163, 184, 34);
    border-radius: 10px;
    color: #CBD5E1;
    font-size: 11px;
    font-weight: 500;
    padding: 8px 10px;
}

QPushButton#ActionTile:hover {
    background-color: rgba(30, 44, 70, 230);
    border: 1px solid rgba(56, 189, 248, 95);
    color: #F8FAFC;
}

QPushButton#QuickCmdBtn {
    background-color: rgba(22, 33, 54, 150);
    border: 1px solid rgba(148, 163, 184, 24);
    border-radius: 7px;
    color: #CBD5E1;
    font-size: 11px;
    text-align: left;
    padding: 6px 10px;
}

QPushButton#QuickCmdBtn:hover {
    background-color: rgba(30, 45, 72, 210);
    border: 1px solid rgba(56, 189, 248, 85);
    color: #F8FAFC;
}

QPushButton#LinkBtn {
    background-color: transparent;
    border: none;
    color: #38BDF8;
    font-size: 11px;
    font-weight: 500;
    padding: 2px 4px;
}

QPushButton#LinkBtn:hover {
    color: #7DD3FC;
}

QPushButton#PrimaryBtn, QPushButton#CyberButton {
    background-color: #2563EB;
    border: 1px solid rgba(96, 165, 250, 90);
    border-radius: 8px;
    color: #F8FAFC;
    font-size: 11px;
    font-weight: 600;
    padding: 7px 14px;
}

QPushButton#PrimaryBtn:hover, QPushButton#CyberButton:hover {
    background-color: #3B82F6;
}

QPushButton#SecondaryBtn {
    background-color: rgba(30, 41, 59, 200);
    border: 1px solid rgba(148, 163, 184, 45);
    border-radius: 8px;
    color: #CBD5E1;
    font-size: 11px;
    font-weight: 500;
    padding: 7px 12px;
}

QPushButton#SecondaryBtn:hover {
    background-color: rgba(51, 65, 85, 210);
    color: #F8FAFC;
}

QPushButton#MuteButton {
    background-color: rgba(30, 41, 59, 200);
    border: 1px solid rgba(148, 163, 184, 48);
    border-radius: 8px;
    color: #CBD5E1;
    font-size: 11px;
    font-weight: 600;
    padding: 7px 12px;
}

QPushButton#MuteButton[muted="true"] {
    background-color: rgba(239, 68, 68, 45);
    border: 1px solid rgba(239, 68, 68, 140);
    color: #FCA5A5;
}

QPushButton#MicOrbBtn {
    background-color: rgba(37, 99, 235, 55);
    border: 1px solid rgba(56, 189, 248, 120);
    border-radius: 20px;
    color: #E0F2FE;
    font-size: 14px;
    font-weight: 600;
}

QPushButton#MicOrbBtn:hover {
    background-color: rgba(56, 189, 248, 85);
}

QLineEdit#SearchInput {
    background-color: rgba(15, 23, 42, 220);
    border: 1px solid rgba(148, 163, 184, 38);
    border-radius: 16px;
    color: #E2E8F0;
    padding: 6px 14px;
    font-size: 11px;
}

QLineEdit#SearchInput:focus {
    border: 1px solid rgba(56, 189, 248, 130);
}

QFrame#BottomVoiceBar {
    background-color: rgba(13, 20, 34, 240);
    border: 1px solid rgba(148, 163, 184, 32);
    border-radius: 14px;
}

QLineEdit#ChatInput {
    background-color: transparent;
    border: none;
    color: #F1F5F9;
    padding: 6px 8px;
    font-size: 12px;
}

QTextEdit#ChatLog {
    background-color: transparent;
    border: none;
    color: #E2E8F0;
    padding: 6px;
    font-size: 12px;
}

QProgressBar {
    background-color: rgba(30, 41, 59, 180);
    border: none;
    border-radius: 3px;
    height: 6px;
    color: transparent;
}

QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #38BDF8);
    border-radius: 3px;
}

QListWidget {
    background-color: transparent;
    border: none;
    color: #CBD5E1;
    font-size: 11px;
}

QListWidget::item {
    padding: 4px 2px;
    border-bottom: 1px solid rgba(148, 163, 184, 16);
}

QCheckBox {
    color: #CBD5E1;
    font-size: 11px;
    spacing: 7px;
}

QCheckBox::indicator {
    width: 14px;
    height: 14px;
    border: 1px solid rgba(148, 163, 184, 95);
    border-radius: 4px;
    background: rgba(15, 23, 42, 220);
}

QCheckBox::indicator:checked {
    background: #06B6D4;
    border: 1px solid #22D3EE;
}

QComboBox {
    background-color: rgba(15, 23, 42, 220);
    border: 1px solid rgba(148, 163, 184, 48);
    border-radius: 6px;
    color: #E2E8F0;
    padding: 5px 10px;
    font-size: 11px;
}

QSlider::groove:horizontal {
    height: 4px;
    background: rgba(30, 41, 59, 200);
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #38BDF8;
    width: 12px;
    height: 12px;
    margin: -4px 0;
    border-radius: 6px;
}

QScrollBar:vertical {
    background: transparent;
    width: 6px;
}

QScrollBar::handle:vertical {
    background: rgba(148, 163, 184, 65);
    border-radius: 3px;
    min-height: 24px;
}
"""

# Backward-compatible alias
JARVIS_QSS = EDWARD_QSS
