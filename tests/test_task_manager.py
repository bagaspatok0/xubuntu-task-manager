"""Unit and headless UI tests for Xubuntu Task Manager."""

import os
import subprocess
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt6.QtWidgets import QApplication

from app import TaskManagerWindow
from monitor import SystemMonitor, format_bytes, format_uptime


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def test_format_bytes():
    assert format_bytes(512) == "512 B"
    assert format_bytes(2048) == "2.0 KB"
    assert format_bytes(5 * 1024 * 1024, per_sec=True) == "5.0 MB/s"


def test_format_uptime():
    assert format_uptime(45) == "0m 45s"
    assert format_uptime(3665) == "1h 01m 05s"
    assert format_uptime(2 * 86400 + 4 * 3600 + 15 * 60) == "2d 04h 15m"


def test_system_monitor_snapshot_and_processes():
    mon = SystemMonitor(history_len=10)
    snap = mon.sample()
    assert snap.mem_total > 0
    assert 0.0 <= snap.cpu_total <= 100.0
    assert snap.process_count > 0
    assert len(mon.cpu_history) == 10

    procs = mon.list_processes()
    assert len(procs) > 0
    assert any(p.pid == os.getpid() for p in procs)


def test_process_terminate_lifecycle():
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        mon = SystemMonitor()
        ok, msg = mon.terminate_process(proc.pid)
        assert ok, msg
        proc.wait(timeout=5)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)


def test_window_instantiation_and_theme_toggle(qapp):
    win = TaskManagerWindow()
    assert win.proc_table.rowCount() > 0
    assert win.tabs.count() == 3

    # Test search filtering
    win.search_input.setText("python")
    assert win.proc_table.rowCount() >= 1

    # Test theme toggle
    assert win._theme_mode == "dark"
    win._toggle_theme()
    assert win._theme_mode == "light"
    win._toggle_theme()
    assert win._theme_mode == "dark"

    # Test pause/resume
    win._toggle_pause(True)
    assert win._paused is True
    win._toggle_pause(False)
    assert win._paused is False
    win.close()
