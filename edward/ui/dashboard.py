"""Modern commercial desktop dashboard for EDWARD AI."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from PySide6.QtCore import Qt, QObject, QThread, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from edward.ui.orb_widget import EdwardOrbWidget
from edward.ui.panels import (
    ActivityTerminalPanel,
    AgentsPanel,
    ConversationPanel,
    MemoryInsightsPanel,
    NotificationsPanel,
    QuickCommandsPanel,
    SystemPerformancePanel,
    TasksCardPanel,
    WorkDetailGlassPanel,
    apply_card_shadow,
)
from edward.ui.theme import EDWARD_QSS
from edward.ui.waveform_widget import WaveformWidget


class AsyncRuntimeBridge(QObject):
    """Runs the asyncio backend, voice pipeline, and scheduler in a background QThread."""

    event_received = Signal(dict)
    metrics_updated = Signal(dict)

    def __init__(self, runtime_factory) -> None:
        super().__init__()
        self._runtime_factory = runtime_factory
        self._loop: asyncio.AbstractEventLoop | None = None
        self._services: dict[str, Any] = {}

    def run(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._main())

    async def _main(self) -> None:
        try:
            self._services = await self._runtime_factory()
            bus = self._services["bus"]

            async def _forward(event: dict[str, Any]) -> None:
                self.event_received.emit(event)

            bus.subscribe(_forward)
            await self._services["scheduler"].start()
            if self._services.get("voice_pipeline") is not None:
                await self._services["voice_pipeline"].start()
                asyncio.create_task(asyncio.to_thread(self._services["voice_pipeline"].stt._ensure_model))
            if self._services.get("watcher") is not None:
                self._services["watcher"].start(asyncio.get_running_loop())
            await bus.emit(
                "message",
                role="assistant",
                content="Hey! All systems are online. Say 'Hey Edward' or press Ctrl+Space whenever you're ready.",
                source="system",
            )
        except Exception as exc:
            self.event_received.emit({"type": "state_changed", "state": "error", "error": str(exc)})
            self.event_received.emit({"type": "message", "role": "assistant", "content": f"Startup error: {exc}", "source": "system"})
            return

        while True:
            try:
                stats = self._services["automation"].get_system_status()
                self.metrics_updated.emit(stats)
            except Exception:
                pass
            await asyncio.sleep(2.0)

    def send_chat(self, text: str) -> None:
        if self._loop and "brain" in self._services:
            asyncio.run_coroutine_threadsafe(
                self._services["brain"].process_message(text, source="text"),
                self._loop,
            )

    def trigger_ptt(self) -> None:
        vp = self._services.get("voice_pipeline")
        if vp is not None:
            vp.trigger_push_to_talk()

    def end_conversation(self) -> None:
        vp = self._services.get("voice_pipeline")
        if self._loop and vp is not None:
            asyncio.run_coroutine_threadsafe(vp.end_conversation(), self._loop)

    def set_mic_muted(self, muted: bool) -> None:
        settings = self._services.get("settings")
        if settings is not None:
            settings.edward_mic_muted = muted

    def update_voice_param(self, key: str, value: Any) -> None:
        settings = self._services.get("settings")
        if settings is not None:
            setattr(settings, key, value)

    def resolve_confirmation(self, cid: str, approved: bool) -> None:
        if self._loop and "automation" in self._services:
            asyncio.run_coroutine_threadsafe(
                self._services["automation"].resolve_confirmation(cid, approved),
                self._loop,
            )


class EdwardDashboard(QMainWindow):
    """Premium desktop dashboard for EDWARD AI."""

    def __init__(self, runtime_factory=None) -> None:
        super().__init__()
        self.setWindowTitle("EDWARD AI — Personal Intelligence Workspace")
        self.resize(1360, 840)
        self.setMinimumSize(1120, 720)
        self.setStyleSheet(EDWARD_QSS)

        root = QWidget()
        root.setObjectName("RootWidget")
        self.setCentralWidget(root)

        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ── Left Navigation Sidebar ──────────────────────────────────────
        sidebar = self._build_sidebar()
        outer.addWidget(sidebar)

        # ── Main Content Shell (Top Bar + Stacked Pages + Voice Bar) ────
        content_wrap = QWidget()
        content_layout = QVBoxLayout(content_wrap)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        content_layout.addWidget(self._build_top_bar())

        body_wrap = QWidget()
        body_layout = QVBoxLayout(body_wrap)
        body_layout.setContentsMargins(20, 14, 20, 16)
        body_layout.setSpacing(14)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_home_page())          # 0: Home
        self.pages.addWidget(self._build_conversations_page()) # 1: Conversations / AI Core
        self.pages.addWidget(self._build_tasks_page())         # 2: Tasks & Alerts
        self.pages.addWidget(self._build_memory_page())        # 3: Memory
        self.pages.addWidget(self._build_settings_page())      # 4: Settings
        body_layout.addWidget(self.pages, 1)

        body_layout.addWidget(self._build_bottom_voice_bar())
        content_layout.addWidget(body_wrap, 1)
        outer.addWidget(content_wrap, 1)

        # Floating Work Detail Glass Window
        self.work_glass_panel = WorkDetailGlassPanel(self)

        # Timers & Shortcuts
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

        self._ptt_shortcut = QShortcut(QKeySequence("Ctrl+Space"), self)
        self._ptt_shortcut.activated.connect(self._on_ptt)
        self._search_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._search_shortcut.activated.connect(self.search_input.setFocus)

        self._bridge: AsyncRuntimeBridge | None = None
        self._thread: QThread | None = None
        if runtime_factory is not None:
            self._start_bridge(runtime_factory)

    # ── Builders ─────────────────────────────────────────────────────────

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(214)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 16, 14, 14)
        layout.setSpacing(14)

        # Brand Header
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        badge = QLabel("E")
        badge.setFixedSize(34, 34)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            "background-color: rgba(37, 99, 235, 65); border: 1px solid rgba(56, 189, 248, 125); "
            "border-radius: 17px; color: #E0F2FE; font-size: 15px; font-weight: 700;"
        )
        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        title = QLabel("EDWARD")
        title.setObjectName("HeaderTitle")
        sub = QLabel("Your AI Companion")
        sub.setObjectName("HeaderSubtitle")
        brand_text.addWidget(title)
        brand_text.addWidget(sub)
        brand_row.addWidget(badge)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        layout.addLayout(brand_row)

        # Navigation Items
        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        nav_items = [
            ("Home", 0),
            ("Conversations", 1),
            ("Tasks & Alerts", 2),
            ("Memory", 3),
            ("Settings", 4),
        ]
        nav_box = QVBoxLayout()
        nav_box.setSpacing(4)
        for idx, (label, page_idx) in enumerate(nav_items):
            btn = QPushButton(f"  {label}")
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if idx == 0:
                btn.setChecked(True)
            btn.clicked.connect(lambda _=False, p=page_idx: self.pages.setCurrentIndex(p))
            self._nav_group.addButton(btn, page_idx)
            nav_box.addWidget(btn)
        layout.addLayout(nav_box)
        layout.addStretch()

        # Bottom Sidebar Voice Card
        voice_card = QFrame()
        voice_card.setObjectName("VoiceSidebarCard")
        vc_layout = QVBoxLayout(voice_card)
        vc_layout.setContentsMargins(12, 10, 12, 12)
        vc_layout.setSpacing(6)

        self.waveform = WaveformWidget(height=28)
        vc_layout.addWidget(self.waveform)

        self.voice_status_lbl = QLabel("Voice Active")
        self.voice_status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.voice_status_lbl.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: 600;")
        tap_lbl = QLabel("Tap to speak...")
        tap_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tap_lbl.setObjectName("SectionMuted")
        vc_layout.addWidget(self.voice_status_lbl)
        vc_layout.addWidget(tap_lbl)

        self.sidebar_mic_btn = QPushButton("Mic")
        self.sidebar_mic_btn.setObjectName("MicOrbBtn")
        self.sidebar_mic_btn.setFixedSize(40, 40)
        self.sidebar_mic_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sidebar_mic_btn.clicked.connect(self._on_ptt)
        vc_layout.addWidget(self.sidebar_mic_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(voice_card)
        return sidebar

    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(52)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(14)

        dot = QLabel("●")
        dot.setStyleSheet("color: #22C55E; font-size: 10px;")
        self.status_badge = QLabel("Online  •  Ready to assist")
        self.status_badge.setStyleSheet("color: #CBD5E1; font-size: 11px; font-weight: 500;")
        self.mic_status = QLabel("MIC: ACTIVE")
        self.mic_status.setObjectName("SectionMuted")

        layout.addWidget(dot)
        layout.addWidget(self.status_badge)
        layout.addSpacing(8)
        layout.addWidget(self.mic_status)
        layout.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setFixedWidth(280)
        self.search_input.setPlaceholderText("Search anything or run command...  (Ctrl + K)")
        self.search_input.returnPressed.connect(self._on_search_enter)
        layout.addWidget(self.search_input)
        layout.addStretch()

        self.sys_panel = SystemPerformancePanel()
        self.clock_label = self.sys_panel.clock_label

        clock_box = QVBoxLayout()
        clock_box.setSpacing(0)
        self.sys_panel.clock_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.sys_panel.date_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        clock_box.addWidget(self.sys_panel.clock_label)
        clock_box.addWidget(self.sys_panel.date_label)
        layout.addLayout(clock_box)

        self.mute_btn = QPushButton("Mute Mic")
        self.mute_btn.setObjectName("MuteButton")
        self.mute_btn.setCheckable(True)
        self.mute_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mute_btn.toggled.connect(self._on_mute_toggled)
        layout.addWidget(self.mute_btn)

        return bar

    def _build_home_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        # Hero Greeting + Quick Action Tiles
        hero = QHBoxLayout()
        hero.setSpacing(16)

        greet_col = QVBoxLayout()
        greet_col.setSpacing(2)
        hour = datetime.now().hour
        tod = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
        greet_title = QLabel(f"{tod}!")
        greet_title.setObjectName("GreetingTitle")
        greet_sub = QLabel("Your workspace is ready. Let's make it productive today.")
        greet_sub.setObjectName("GreetingSub")
        greet_col.addWidget(greet_title)
        greet_col.addWidget(greet_sub)
        hero.addLayout(greet_col)
        hero.addStretch()

        tiles = [
            ("Open VS Code", lambda: self._send_command("open vscode")),
            ("New Task", lambda: self._switch_page(2)),
            ("Browse Web", lambda: self._send_command("open google.com")),
            ("AI Chat", lambda: self._switch_page(1)),
        ]
        for label, handler in tiles:
            tile = QPushButton(label)
            tile.setObjectName("ActionTile")
            tile.setFixedSize(98, 52)
            tile.setCursor(Qt.CursorShape.PointingHandCursor)
            tile.clicked.connect(handler)
            hero.addWidget(tile)

        layout.addLayout(hero)

        # Middle 3-Column Stage: System Status | AI Core | Live Activity
        mid = QHBoxLayout()
        mid.setSpacing(14)

        self.sys_panel.setFixedHeight(220)
        self.orb = EdwardOrbWidget()
        self.activity_panel = ActivityTerminalPanel()
        self.activity_panel.setFixedHeight(220)
        self.activity_panel.log_event("EDWARD core online")
        self.activity_panel.view_all_requested.connect(lambda: self._switch_page(1))

        mid.addWidget(self.sys_panel, 2, Qt.AlignmentFlag.AlignVCenter)
        mid.addWidget(self.orb, 5)
        mid.addWidget(self.activity_panel, 2, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(mid, 3)

        # Bottom 4-Card Row (Consistent Dimensions)
        bottom = QHBoxLayout()
        bottom.setSpacing(14)

        self.agents_panel = AgentsPanel()
        self.agents_panel.view_all_requested.connect(lambda: self._switch_page(1))

        self.tasks_card = TasksCardPanel()
        self.tasks_card.view_all_requested.connect(lambda: self._switch_page(2))

        self.memory_card = MemoryInsightsPanel()
        self.memory_card.view_details_requested.connect(lambda: self._switch_page(3))

        self.quick_cmds = QuickCommandsPanel()
        self.quick_cmds.command_triggered.connect(self._send_command)

        for card in (self.agents_panel, self.tasks_card, self.memory_card, self.quick_cmds):
            card.setFixedHeight(188)
            bottom.addWidget(card, 1)

        layout.addLayout(bottom)
        return page

    def _build_conversations_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.conv_panel = ConversationPanel()
        layout.addWidget(self.conv_panel, 1)
        return page

    def _build_tasks_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.notif_panel = NotificationsPanel()
        layout.addWidget(self.notif_panel, 1)
        return page

    def _build_memory_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        card = QFrame()
        card.setObjectName("DashCard")
        apply_card_shadow(card)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(10)

        title = QLabel("Long-Term Memory")
        title.setObjectName("PanelTitle")
        desc = QLabel(
            "Ask EDWARD to remember preferences, project context, or personal notes — they are stored locally in SQLite."
        )
        desc.setWordWrap(True)
        desc.setObjectName("GreetingSub")
        cl.addWidget(title)
        cl.addWidget(desc)
        cl.addStretch()

        layout.addWidget(card, 1)
        return page

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        voice_panel = QFrame()
        voice_panel.setObjectName("DashCard")
        apply_card_shadow(voice_panel)
        vp_layout = QVBoxLayout(voice_panel)
        vp_layout.setContentsMargins(20, 16, 20, 16)
        vp_layout.setSpacing(10)

        vp_title = QLabel("Voice & Conversation Settings")
        vp_title.setObjectName("PanelTitle")
        vp_layout.addWidget(vp_title)

        self.sens_slider = self._add_slider(vp_layout, "Mic Sensitivity", 5, 100, 50)
        self.speed_slider = self._add_slider(vp_layout, "Speech Speed", 50, 180, 100)
        self.vol_slider = self._add_slider(vp_layout, "Speech Volume", 0, 100, 90)
        self.silence_slider = self._add_slider(vp_layout, "Silence Timeout", 5, 40, 16)
        self.session_slider = self._add_slider(vp_layout, "Session Timeout", 30, 300, 120)

        self.sens_slider.valueChanged.connect(lambda v: self._update_voice("edward_mic_sensitivity", v / 100.0))
        self.speed_slider.valueChanged.connect(lambda v: self._update_voice("edward_tts_speed", v / 100.0))
        self.vol_slider.valueChanged.connect(lambda v: self._update_voice("edward_tts_volume", v / 100.0))
        self.silence_slider.valueChanged.connect(lambda v: self._update_voice("edward_silence_timeout_sec", v / 10.0))
        self.session_slider.valueChanged.connect(lambda v: self._update_voice("edward_session_timeout_sec", float(v)))

        voice_lbl = QLabel("TTS Voice")
        voice_lbl.setObjectName("MetricLabel")
        vp_layout.addWidget(voice_lbl)
        self.voice_combo = QComboBox()
        self.voice_combo.addItems(["en-GB-RyanNeural", "en-US-GuyNeural", "en-US-JennyNeural", "en-GB-SoniaNeural"])
        self.voice_combo.currentTextChanged.connect(lambda v: self._update_voice("edward_tts_voice", v))
        vp_layout.addWidget(self.voice_combo)

        self.auto_conv_cb = QCheckBox("Auto Conversation")
        self.auto_conv_cb.setChecked(True)
        self.auto_conv_cb.toggled.connect(lambda c: self._update_voice("edward_auto_conversation", c))
        self.cont_listen_cb = QCheckBox("Continuous Listening")
        self.cont_listen_cb.setChecked(True)
        self.cont_listen_cb.toggled.connect(lambda c: self._update_voice("edward_continuous_listening", c))
        self.wake_cb = QCheckBox("Wake Word ('Hey Edward')")
        self.wake_cb.setChecked(True)
        self.wake_cb.toggled.connect(lambda c: self._update_voice("edward_wake_word_enabled", c))
        self.barge_in_cb = QCheckBox("Voice Interruption (Barge-In)")
        self.barge_in_cb.setChecked(True)
        self.barge_in_cb.toggled.connect(lambda c: self._update_voice("edward_voice_interruption", c))

        for cb in (self.auto_conv_cb, self.cont_listen_cb, self.wake_cb, self.barge_in_cb):
            vp_layout.addWidget(cb)
        vp_layout.addStretch()

        layout.addWidget(voice_panel, 1)
        return page

    def _build_bottom_voice_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("BottomVoiceBar")
        bar.setFixedHeight(52)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(14, 6, 12, 6)
        layout.setSpacing(10)

        self.ptt_btn = QPushButton("●  Listening Mode")
        self.ptt_btn.setObjectName("SecondaryBtn")
        self.ptt_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ptt_btn.clicked.connect(self._on_ptt)

        self.chat_input = QLineEdit()
        self.chat_input.setObjectName("ChatInput")
        self.chat_input.setPlaceholderText("Talk to EDWARD or type a command...")
        self.chat_input.returnPressed.connect(self._on_send_text)

        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("PrimaryBtn")
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.clicked.connect(self._on_send_text)

        self.standby_btn = QPushButton("Standby")
        self.standby_btn.setObjectName("SecondaryBtn")
        self.standby_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.standby_btn.clicked.connect(self._on_standby)

        self.glass_toggle_btn = QPushButton("Work Detail")
        self.glass_toggle_btn.setObjectName("SecondaryBtn")
        self.glass_toggle_btn.setCheckable(True)
        self.glass_toggle_btn.setChecked(False)
        self.glass_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.glass_toggle_btn.toggled.connect(self._toggle_work_glass)

        layout.addWidget(self.ptt_btn)
        layout.addWidget(self.chat_input, 1)
        layout.addWidget(self.standby_btn)
        layout.addWidget(self.glass_toggle_btn)
        layout.addWidget(self.send_btn)
        return bar

    # ── Helpers & Slots ──────────────────────────────────────────────────

    @staticmethod
    def _add_slider(parent_layout: QVBoxLayout, label: str, min_v: int, max_v: int, val: int) -> QSlider:
        lbl = QLabel(label)
        lbl.setObjectName("MetricLabel")
        parent_layout.addWidget(lbl)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_v, max_v)
        slider.setValue(val)
        parent_layout.addWidget(slider)
        return slider

    def _switch_page(self, page_idx: int) -> None:
        self.pages.setCurrentIndex(page_idx)
        btn = self._nav_group.button(page_idx)
        if btn is not None:
            btn.setChecked(True)

    def _start_bridge(self, runtime_factory) -> None:
        self._thread = QThread(self)
        self._bridge = AsyncRuntimeBridge(runtime_factory)
        self._bridge.moveToThread(self._thread)
        self._thread.started.connect(self._bridge.run)
        self._bridge.event_received.connect(self._handle_event)
        self._bridge.metrics_updated.connect(self.sys_panel.update_metrics)
        self.notif_panel.confirmation_decided.connect(self._bridge.resolve_confirmation)
        self._thread.start()

    def _update_clock(self) -> None:
        self.sys_panel.update_clock()

    def _on_mute_toggled(self, muted: bool) -> None:
        self.mute_btn.setProperty("muted", "true" if muted else "false")
        self.mute_btn.style().unpolish(self.mute_btn)
        self.mute_btn.style().polish(self.mute_btn)
        self.mute_btn.setText("Unmute Mic" if muted else "Mute Mic")
        self.mic_status.setText("MIC: MUTED" if muted else "MIC: ACTIVE")
        self.voice_status_lbl.setText("Mic Muted" if muted else "Voice Active")
        if self._bridge:
            self._bridge.set_mic_muted(muted)

    def _update_voice(self, key: str, value: Any) -> None:
        if self._bridge:
            self._bridge.update_voice_param(key, value)

    def _on_ptt(self) -> None:
        if self._bridge:
            self._bridge.trigger_ptt()

    def _on_standby(self) -> None:
        if self._bridge:
            self._bridge.end_conversation()

    def _toggle_work_glass(self, checked: bool) -> None:
        if checked:
            self.work_glass_panel.show()
            self.work_glass_panel.raise_()
            self.work_glass_panel.activateWindow()
        else:
            self.work_glass_panel.hide()

    def _on_search_enter(self) -> None:
        text = self.search_input.text().strip()
        if not text:
            return
        self.search_input.clear()
        self._send_command(text)

    def _send_command(self, text: str) -> None:
        if self._bridge:
            self._bridge.send_chat(text)

    def _on_send_text(self) -> None:
        text = self.chat_input.text().strip()
        if not text:
            return
        self.chat_input.clear()
        self._send_command(text)

    def closeEvent(self, event) -> None:  # noqa: ANN001
        self.orb._timer.stop()
        self._clock_timer.stop()
        self.work_glass_panel.close()
        if self._thread is not None and self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(1000)
        super().closeEvent(event)

    def _handle_event(self, event: dict[str, Any]) -> None:
        etype = event.get("type")
        if etype == "state_changed":
            state = event.get("state", "idle")
            self.orb.set_state(state)
            self.activity_panel.log_event(f"State changed to {state}")
            pretty = "Ready to assist" if state == "idle" else state.replace("_", " ").title()
            self.status_badge.setText(f"Online  •  {pretty}")
            self.agents_panel.set_agent_status("voice", pretty, "#38BDF8" if state != "standby" else "#94A3B8")
            if state in ("thinking", "processing"):
                self.agents_panel.set_agent_status("brain", "Working...", "#38BDF8")
            else:
                self.agents_panel.set_agent_status("brain", "Ready", "#22C55E")
        elif etype == "waveform":
            samples = event.get("samples", [])
            self.waveform.set_samples(samples)
            if samples:
                self.orb.set_audio_level(sum(samples) / len(samples))
        elif etype == "message":
            role = event.get("role", "assistant")
            content = event.get("content", "")
            self.conv_panel.append_message(
                role=role,
                content=content,
                source=event.get("source", "text"),
            )
            if role == "assistant":
                preview = content[:110] + ("..." if len(content) > 110 else "")
                self.memory_card.update_insight(preview, "Latest response")
            if role == "assistant" and event.get("tool_calls"):
                self.work_glass_panel.show_work_explanation("Latest Action & Explanation", content)
        elif etype == "wake_word_detected":
            self.activity_panel.log_event("Wake word detected: Hey Edward")
        elif etype == "interrupted":
            self.activity_panel.log_event("Voice barge-in detected")
        elif etype == "reminder_triggered":
            self.notif_panel.add_notification(f"Reminder: {event.get('message')}")
            self.activity_panel.log_event(f"Reminder: {event.get('message')}")
        elif etype == "confirmation_required":
            self.notif_panel.show_confirmation(event.get("confirmation", {}))
        elif etype == "workspace_activity":
            self.notif_panel.add_notification(f"File {event.get('event_type', '').upper()}: {event.get('path')}")
