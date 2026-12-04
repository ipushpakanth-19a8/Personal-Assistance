"""Windows system performance and hardware metrics via psutil."""

from __future__ import annotations

import platform
from typing import Any

import psutil


def collect_system_status() -> dict[str, Any]:
    """Return real-time CPU, RAM, disk, battery, and OS metrics."""
    cpu_percent = psutil.cpu_percent(interval=0.1)
    vm = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\" if platform.system() == "Windows" else "/")
    battery = psutil.sensors_battery()

    return {
        "os": f"{platform.system()} {platform.release()}",
        "hostname": platform.node(),
        "cpu_percent": round(cpu_percent, 1),
        "cpu_cores": psutil.cpu_count(logical=True) or 1,
        "ram_percent": round(vm.percent, 1),
        "ram_used_gb": round(vm.used / (1024**3), 2),
        "ram_total_gb": round(vm.total / (1024**3), 2),
        "disk_percent": round(disk.percent, 1),
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "disk_total_gb": round(disk.total / (1024**3), 2),
        "battery_percent": round(battery.percent, 1) if battery else None,
        "battery_plugged": bool(battery.power_plugged) if battery else None,
    }
