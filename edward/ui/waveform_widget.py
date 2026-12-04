"""Refined voice waveform visualizer using QPainter."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget


class WaveformWidget(QWidget):
    """Renders clean, subtle symmetrical audio bars."""

    def __init__(self, parent: QWidget | None = None, height: int = 34) -> None:
        super().__init__(parent)
        self.setMinimumHeight(height)
        self.setMaximumHeight(height + 8)
        self._samples: list[float] = [0.06] * 28

    def set_samples(self, samples: list[float]) -> None:
        if samples:
            self._samples = [max(0.05, min(1.0, float(s))) for s in samples[:28]]
            self.update()

    def paintEvent(self, event) -> None:  # noqa: ANN001
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        n = len(self._samples)
        if n == 0 or w <= 0:
            return

        bar_space = w / n
        bar_w = max(2.0, min(4.0, bar_space * 0.5))
        mid_y = h / 2.0

        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(56, 189, 248, 220))
        grad.setColorAt(0.5, QColor(59, 130, 246, 235))
        grad.setColorAt(1.0, QColor(56, 189, 248, 220))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)

        for i, amp in enumerate(self._samples):
            bar_h = max(3.0, amp * (h - 6))
            x = i * bar_space + (bar_space - bar_w) / 2.0
            y = mid_y - bar_h / 2.0
            painter.drawRoundedRect(QRectF(x, y, bar_w, bar_h), 1.5, 1.5)
