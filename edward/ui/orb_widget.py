"""Real-time Three.js + GLSL 3D Holographic AI Core widget embedded via Qt WebEngine."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget


class EdwardOrbWidget(QWidget):
    """Hosts the Three.js WebGL 3D AI Core with transparent background and state reactivity."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(420, 340)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._state = "idle"
        self._audio_level = 0.0
        self._low_effects = False
        self._page_ready = False

        # Kept for backward compatibility with dashboard/test cleanup
        self._timer = QTimer(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._view = QWebEngineView(self)
        self._view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self._view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._view.page().setBackgroundColor(Qt.GlobalColor.transparent)

        settings = self._view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.ShowScrollBars, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)

        self._view.loadFinished.connect(self._on_load_finished)
        html_path = Path(__file__).resolve().parent / "assets" / "ai_core.html"
        self._view.setUrl(QUrl.fromLocalFile(str(html_path)))
        layout.addWidget(self._view)

    def _on_load_finished(self, ok: bool) -> None:
        self._page_ready = ok
        if ok:
            self._push_state()
            self._push_audio()
            self._push_low_effects()

    def _push_low_effects(self) -> None:
        if self._page_ready:
            val = "true" if self._low_effects else "false"
            self._view.page().runJavaScript(f"window.setLowEffectsMode && window.setLowEffectsMode({val});")

    def _push_state(self) -> None:
        if self._page_ready:
            safe = self._state.replace("'", "")
            self._view.page().runJavaScript(f"window.setEdwardState && window.setEdwardState('{safe}');")

    def _push_audio(self) -> None:
        if self._page_ready:
            self._view.page().runJavaScript(f"window.setEdwardAudio && window.setEdwardAudio({self._audio_level:.3f});")

    def set_state(self, state: str) -> None:
        self._state = state.lower()
        self._push_state()

    def set_audio_level(self, level: float) -> None:
        self._audio_level = max(0.0, min(1.0, float(level)))
        self._push_audio()

    def set_low_effects(self, enabled: bool) -> None:
        self._low_effects = bool(enabled)
        self._push_low_effects()
