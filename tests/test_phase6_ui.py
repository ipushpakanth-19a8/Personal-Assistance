"""Phase 6 tests: PySide6 Dashboard, Orb, Waveform, and Panels."""

from __future__ import annotations

import os

from PySide6.QtWidgets import QApplication

from edward.ui.dashboard import EdwardDashboard


def test_dashboard_widgets_initialize():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    dash = EdwardDashboard(runtime_factory=None)

    dash.orb.set_state("listening")
    dash.orb.set_state("thinking")
    dash.orb.set_state("speaking")
    dash.orb.set_state("error")
    dash.orb.set_state("idle")

    dash.waveform.set_samples([0.2, 0.5, 0.8, 0.4] * 8)
    dash.sys_panel.update_metrics(
        {"cpu_percent": 18.5, "cpu_cores": 8, "ram_percent": 42.0, "ram_used_gb": 6.7, "ram_total_gb": 16.0, "disk_percent": 55.0, "disk_free_gb": 200.0}
    )
    dash.conv_panel.append_message("user", "Hey Edward", source="voice")
    dash.conv_panel.append_message("assistant", "Good evening! Systems are online.")
    dash.notif_panel.add_notification("REMINDER: Study DSA at 7 PM")
    dash.work_glass_panel.show_work_explanation("DAY 1", "Install Python and VS Code; run hello.py.")

    assert dash.windowTitle().startswith("EDWARD AI")
    dash.orb._timer.stop()
    dash._clock_timer.stop()
    dash.close()
    dash.deleteLater()
    app.processEvents()
