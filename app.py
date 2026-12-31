"""Xubuntu Task Manager — Modern, elegant Linux system & process monitor."""

from __future__ import annotations

import datetime
import os
import sys
from typing import Dict, List, Optional

import psutil
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QColor, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from monitor import (
    ProcessInfo,
    SystemMonitor,
    SystemSnapshot,
    format_bytes,
    format_uptime,
)
from theme import ThemePalette, get_palette, get_stylesheet
from widgets import AreaChartWidget, CoreBarGrid, KpiCard


class NumericTableItem(QTableWidgetItem):
    """QTableWidgetItem that sorts by a numeric key."""

    def __init__(self, text: str, sort_value: float) -> None:
        super().__init__(text)
        self._sort_value = sort_value

    def __lt__(self, other: QTableWidgetItem) -> bool:
        if isinstance(other, NumericTableItem):
            return self._sort_value < other._sort_value
        return super().__lt__(other)


class ProcessDetailsDialog(QDialog):
    """Modal dialog showing detailed information for a selected process."""

    def __init__(self, proc: ProcessInfo, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Process Details — {proc.name} (PID {proc.pid})")
        self.setMinimumWidth(520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(16, 14, 16, 14)
        form.setSpacing(8)

        started = (
            datetime.datetime.fromtimestamp(proc.create_time).strftime("%Y-%m-%d %H:%M:%S")
            if proc.create_time > 0
            else "—"
        )

        rows = [
            ("Name", proc.name),
            ("PID / Parent PID", f"{proc.pid} / {proc.ppid}"),
            ("User", proc.username),
            ("Status", proc.status.capitalize()),
            ("CPU Usage", f"{proc.cpu_percent:.1f}%"),
            ("Memory (RSS)", f"{format_bytes(proc.memory_rss_bytes)} ({proc.memory_percent:.1f}%)"),
            ("Threads", str(proc.num_threads)),
            ("Priority (Nice)", str(proc.nice)),
            ("Started", started),
            ("Command Line", proc.cmdline or "—"),
        ]
        for label, value in rows:
            val_lbl = QLabel(value)
            val_lbl.setWordWrap(True)
            val_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            form.addRow(QLabel(f"<b>{label}:</b>"), val_lbl)

        layout.addWidget(card)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class TaskManagerWindow(QMainWindow):
    """Main application window for Xubuntu Task Manager."""

    COL_PID = 0
    COL_NAME = 1
    COL_USER = 2
    COL_STATUS = 3
    COL_CPU = 4
    COL_MEM = 5
    COL_THREADS = 6
    COL_NICE = 7
    COL_CMD = 8

    def __init__(self, monitor: Optional[SystemMonitor] = None) -> None:
        super().__init__()
        self.monitor = monitor or SystemMonitor(history_len=60)
        self._theme_mode = "dark"
        self._palette: ThemePalette = get_palette(self._theme_mode)
        self._paused = False
        self._selected_pid: Optional[int] = None
        self._latest_processes: Dict[int, ProcessInfo] = {}

        self.setWindowTitle("Xubuntu Task Manager")
        self.resize(1160, 740)
        self.setMinimumSize(880, 560)

        self._build_ui()
        self._apply_theme()
        self._setup_shortcuts()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh_all)
        self._timer.start(1000)

        self.refresh_all()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Header Bar
        header = QFrame()
        header.setObjectName("HeaderBar")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 12, 20, 12)
        header_layout.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        app_title = QLabel("Xubuntu Task Manager")
        app_title.setObjectName("AppTitle")
        self.host_subtitle = QLabel(
            f"{self.monitor.hostname}  •  {self.monitor.os_name}  •  Kernel {self.monitor.kernel}"
        )
        self.host_subtitle.setObjectName("SubtitleLabel")
        title_col.addWidget(app_title)
        title_col.addWidget(self.host_subtitle)
        header_layout.addLayout(title_col)

        header_layout.addStretch()

        self.uptime_badge = QLabel("Uptime: —")
        self.uptime_badge.setObjectName("BadgeLabel")
        header_layout.addWidget(self.uptime_badge)

        self.refresh_combo = QComboBox()
        self.refresh_combo.addItem("0.5s", 500)
        self.refresh_combo.addItem("1s", 1000)
        self.refresh_combo.addItem("2s", 2000)
        self.refresh_combo.addItem("5s", 5000)
        self.refresh_combo.setCurrentIndex(1)
        self.refresh_combo.setToolTip("Update interval")
        self.refresh_combo.currentIndexChanged.connect(self._on_interval_changed)
        header_layout.addWidget(self.refresh_combo)

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setCheckable(True)
        self.pause_btn.clicked.connect(self._toggle_pause)
        header_layout.addWidget(self.pause_btn)

        self.theme_btn = QPushButton("Light Mode")
        self.theme_btn.clicked.connect(self._toggle_theme)
        header_layout.addWidget(self.theme_btn)

        main_layout.addWidget(header)

        # Body container
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(18, 14, 18, 12)
        body_layout.setSpacing(12)

        # Top KPI Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_cpu = KpiCard("CPU Usage", self._palette.accent_cyan)
        self.kpi_mem = KpiCard("Memory", self._palette.accent_emerald)
        self.kpi_net = KpiCard("Network I/O", self._palette.accent_violet)
        self.kpi_proc = KpiCard("Processes", self._palette.accent_amber, show_sparkline=False)

        kpi_row.addWidget(self.kpi_cpu, 1)
        kpi_row.addWidget(self.kpi_mem, 1)
        kpi_row.addWidget(self.kpi_net, 1)
        kpi_row.addWidget(self.kpi_proc, 1)
        body_layout.addLayout(kpi_row)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_processes_tab(), "Processes")
        self.tabs.addTab(self._build_performance_tab(), "Performance")
        self.tabs.addTab(self._build_storage_tab(), "Storage & System")
        body_layout.addWidget(self.tabs, 1)

        main_layout.addWidget(body, 1)

        # Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

    def _build_processes_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(10)

        # Search & filter bar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search process name, PID, user, or command... (Ctrl+F)")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._render_process_table)
        toolbar.addWidget(self.search_input, 1)

        self.filter_combo = QComboBox()
        self.filter_combo.addItem("All Processes", "all")
        self.filter_combo.addItem("My Processes", "mine")
        self.filter_combo.addItem("Active (CPU > 0%)", "active")
        self.filter_combo.currentIndexChanged.connect(self._render_process_table)
        toolbar.addWidget(self.filter_combo)

        layout.addLayout(toolbar)

        # Process Table
        self.proc_table = QTableWidget(0, 9)
        self.proc_table.setHorizontalHeaderLabels(
            ["PID", "Name", "User", "Status", "CPU %", "Memory", "Threads", "Nice", "Command"]
        )
        self.proc_table.setAlternatingRowColors(True)
        self.proc_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.proc_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.proc_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.proc_table.setShowGrid(False)
        self.proc_table.verticalHeader().setVisible(False)
        self.proc_table.verticalHeader().setDefaultSectionSize(30)
        self.proc_table.setSortingEnabled(True)
        self.proc_table.sortByColumn(self.COL_CPU, Qt.SortOrder.DescendingOrder)
        self.proc_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.proc_table.customContextMenuRequested.connect(self._open_proc_context_menu)
        self.proc_table.itemSelectionChanged.connect(self._on_proc_selection_changed)
        self.proc_table.itemDoubleClicked.connect(lambda _: self._show_selected_details())

        hdr = self.proc_table.horizontalHeader()
        hdr.setSectionResizeMode(self.COL_PID, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(self.COL_NAME, QHeaderView.ResizeMode.Interactive)
        self.proc_table.setColumnWidth(self.COL_NAME, 190)
        hdr.setSectionResizeMode(self.COL_USER, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(self.COL_STATUS, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(self.COL_CPU, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(self.COL_MEM, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(self.COL_THREADS, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(self.COL_NICE, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(self.COL_CMD, QHeaderView.ResizeMode.Stretch)

        layout.addWidget(self.proc_table, 1)

        # Bottom Action Bar
        action_bar = QHBoxLayout()
        action_bar.setSpacing(8)

        self.proc_count_label = QLabel("0 processes shown")
        self.proc_count_label.setObjectName("SubtitleLabel")
        action_bar.addWidget(self.proc_count_label)
        action_bar.addStretch()

        self.details_btn = QPushButton("Details")
        self.details_btn.setEnabled(False)
        self.details_btn.clicked.connect(self._show_selected_details)
        action_bar.addWidget(self.details_btn)

        self.renice_btn = QPushButton("Priority")
        self.renice_btn.setEnabled(False)
        self.renice_btn.clicked.connect(self._renice_selected)
        action_bar.addWidget(self.renice_btn)

        self.pause_proc_btn = QPushButton("Suspend")
        self.pause_proc_btn.setEnabled(False)
        self.pause_proc_btn.clicked.connect(self._suspend_or_resume_selected)
        action_bar.addWidget(self.pause_proc_btn)

        self.end_btn = QPushButton("End Task")
        self.end_btn.setObjectName("PrimaryButton")
        self.end_btn.setEnabled(False)
        self.end_btn.clicked.connect(lambda: self._terminate_selected(force=False))
        action_bar.addWidget(self.end_btn)

        self.kill_btn = QPushButton("Force Kill")
        self.kill_btn.setObjectName("DangerButton")
        self.kill_btn.setEnabled(False)
        self.kill_btn.clicked.connect(lambda: self._terminate_selected(force=True))
        action_bar.addWidget(self.kill_btn)

        layout.addLayout(action_bar)
        return tab

    def _build_performance_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(12)

        charts_grid = QGridLayout()
        charts_grid.setSpacing(12)

        self.cpu_chart = AreaChartWidget(
            title="CPU Utilization History",
            primary_label="Total",
            primary_color=self._palette.accent_cyan,
            fixed_max=100.0,
        )
        self.mem_chart = AreaChartWidget(
            title="Memory Utilization History",
            primary_label="RAM",
            primary_color=self._palette.accent_emerald,
            fixed_max=100.0,
        )
        self.net_chart = AreaChartWidget(
            title="Network Throughput",
            primary_label="Download",
            primary_color=self._palette.accent_violet,
            secondary_label="Upload",
            secondary_color=self._palette.accent_amber,
            fixed_max=None,
        )
        self.disk_chart = AreaChartWidget(
            title="Disk I/O Throughput",
            primary_label="Read",
            primary_color=self._palette.accent_cyan,
            secondary_label="Write",
            secondary_color=self._palette.accent_rose,
            fixed_max=None,
        )

        charts_grid.addWidget(self.cpu_chart, 0, 0)
        charts_grid.addWidget(self.mem_chart, 0, 1)
        charts_grid.addWidget(self.net_chart, 1, 0)
        charts_grid.addWidget(self.disk_chart, 1, 1)

        layout.addLayout(charts_grid, 1)

        core_count = psutil.cpu_count(logical=True) or 1
        self.core_grid = CoreBarGrid(core_count=core_count)
        layout.addWidget(self.core_grid)

        return tab

    def _build_storage_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(12)

        # System Info Card
        sys_card = QFrame()
        sys_card.setObjectName("Card")
        sys_layout = QVBoxLayout(sys_card)
        sys_layout.setContentsMargins(16, 14, 16, 14)
        sys_layout.setSpacing(10)

        sys_title = QLabel("System Information")
        sys_title.setObjectName("CardTitle")
        sys_layout.addWidget(sys_title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(6)

        self.sys_labels: Dict[str, QLabel] = {}
        fields = [
            ("os", "Operating System", self.monitor.os_name),
            ("host", "Hostname", self.monitor.hostname),
            ("kernel", "Kernel", f"{self.monitor.kernel} ({self.monitor.arch})"),
            ("cpu", "Processor", self.monitor.cpu_model),
            ("load", "Load Average (1m / 5m / 15m)", "—"),
            ("swap", "Swap Memory", "—"),
        ]
        for idx, (key, label_text, init_val) in enumerate(fields):
            row = idx // 2
            col = (idx % 2) * 2
            k_lbl = QLabel(f"<b>{label_text}:</b>")
            k_lbl.setObjectName("SubtitleLabel")
            v_lbl = QLabel(init_val)
            v_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(k_lbl, row, col)
            grid.addWidget(v_lbl, row, col + 1)
            self.sys_labels[key] = v_lbl

        sys_layout.addLayout(grid)
        layout.addWidget(sys_card)

        # Disk Partitions Table
        self.disk_table = QTableWidget(0, 6)
        self.disk_table.setHorizontalHeaderLabels(
            ["Device", "Mountpoint", "Type", "Used", "Free", "Total (Usage %)"]
        )
        self.disk_table.setAlternatingRowColors(True)
        self.disk_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.disk_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.disk_table.setShowGrid(False)
        self.disk_table.verticalHeader().setVisible(False)
        self.disk_table.verticalHeader().setDefaultSectionSize(30)

        dh = self.disk_table.horizontalHeader()
        dh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        dh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        dh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        dh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        dh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        dh.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)

        layout.addWidget(self.disk_table, 1)
        return tab

    def _setup_shortcuts(self) -> None:
        find_sc = QShortcut(QKeySequence("Ctrl+F"), self)
        find_sc.activated.connect(self._focus_search)

        del_sc = QShortcut(QKeySequence(Qt.Key.Key_Delete), self)
        del_sc.activated.connect(lambda: self._terminate_selected(force=False))

    def _focus_search(self) -> None:
        self.tabs.setCurrentIndex(0)
        self.search_input.setFocus()
        self.search_input.selectAll()

    def _on_interval_changed(self) -> None:
        ms = self.refresh_combo.currentData()
        if ms:
            self._timer.setInterval(int(ms))

    def _toggle_pause(self, checked: bool) -> None:
        self._paused = checked
        self.pause_btn.setText("Resume" if checked else "Pause")
        self.status_bar.showMessage("Live updates paused" if checked else "Live updates resumed", 3000)

    def _toggle_theme(self) -> None:
        self._theme_mode = "light" if self._theme_mode == "dark" else "dark"
        self.theme_btn.setText("Dark Mode" if self._theme_mode == "light" else "Light Mode")
        self._apply_theme()

    def _apply_theme(self) -> None:
        self._palette = get_palette(self._theme_mode)
        self.setStyleSheet(get_stylesheet(self._palette))

        self.kpi_cpu.set_accent(self._palette.accent_cyan)
        self.kpi_mem.set_accent(self._palette.accent_emerald)
        self.kpi_net.set_accent(self._palette.accent_violet)
        self.kpi_proc.set_accent(self._palette.accent_amber)

        self.cpu_chart.set_palette(self._palette)
        self.cpu_chart.set_colors(self._palette.accent_cyan)
        self.mem_chart.set_palette(self._palette)
        self.mem_chart.set_colors(self._palette.accent_emerald)
        self.net_chart.set_palette(self._palette)
        self.net_chart.set_colors(self._palette.accent_violet, self._palette.accent_amber)
        self.disk_chart.set_palette(self._palette)
        self.disk_chart.set_colors(self._palette.accent_cyan, self._palette.accent_rose)
        self.core_grid.set_palette(self._palette)

    def refresh_all(self) -> None:
        """Sample metrics and update all tabs unless paused."""
        if self._paused:
            return

        snap = self.monitor.sample()
        self._update_kpis_and_charts(snap)

        procs = self.monitor.list_processes()
        self._latest_processes = {p.pid: p for p in procs}
        self._render_process_table()
        self._update_storage_tab(snap)

    def _update_kpis_and_charts(self, snap: SystemSnapshot) -> None:
        freq_ghz = f"{snap.cpu_freq_mhz / 1000.0:.2f} GHz" if snap.cpu_freq_mhz else "—"
        self.kpi_cpu.update_card(
            f"{snap.cpu_total:.1f}%",
            f"{len(snap.cpu_per_core)} cores  •  {freq_ghz}",
            self.monitor.cpu_history,
            max_value=100.0,
        )

        self.kpi_mem.update_card(
            f"{snap.mem_percent:.1f}%",
            f"{format_bytes(snap.mem_used)} / {format_bytes(snap.mem_total)}",
            self.monitor.mem_history,
            max_value=100.0,
        )

        net_combined = [r + t for r, t in zip(self.monitor.net_rx_history, self.monitor.net_tx_history)]
        self.kpi_net.update_card(
            format_bytes(snap.net_rx_bytes_sec, per_sec=True),
            f"Up: {format_bytes(snap.net_tx_bytes_sec, per_sec=True)}",
            net_combined,
            max_value=None,
        )

        self.kpi_proc.update_card(
            str(snap.process_count),
            f"{snap.thread_count} threads  •  Load {snap.load_avg[0]:.2f}",
        )

        self.uptime_badge.setText(f"Uptime: {format_uptime(snap.uptime_seconds)}")

        self.cpu_chart.update_series(
            self.monitor.cpu_history,
            f"{snap.cpu_total:.1f}%",
        )
        self.mem_chart.update_series(
            self.monitor.mem_history,
            f"{snap.mem_percent:.1f}% ({format_bytes(snap.mem_used)})",
        )
        self.net_chart.update_series(
            self.monitor.net_rx_history,
            format_bytes(snap.net_rx_bytes_sec, per_sec=True),
            self.monitor.net_tx_history,
            format_bytes(snap.net_tx_bytes_sec, per_sec=True),
        )
        self.disk_chart.update_series(
            self.monitor.disk_read_history,
            format_bytes(snap.disk_read_bytes_sec, per_sec=True),
            self.monitor.disk_write_history,
            format_bytes(snap.disk_write_bytes_sec, per_sec=True),
        )
        self.core_grid.update_cores(snap.cpu_per_core)

    def _render_process_table(self) -> None:
        query = self.search_input.text().strip().lower()
        mode = self.filter_combo.currentData()
        current_user = self.monitor.current_user

        filtered: List[ProcessInfo] = []
        for proc in self._latest_processes.values():
            if mode == "mine" and current_user and proc.username != current_user:
                continue
            if mode == "active" and proc.cpu_percent <= 0.0:
                continue
            if query:
                haystack = f"{proc.pid} {proc.name} {proc.username} {proc.cmdline}".lower()
                if query not in haystack:
                    continue
            filtered.append(proc)

        # Preserve sort state while repopulating
        hdr = self.proc_table.horizontalHeader()
        sort_col = hdr.sortIndicatorSection()
        sort_order = hdr.sortIndicatorOrder()
        selected_pid = self._selected_pid

        self.proc_table.setSortingEnabled(False)
        self.proc_table.setRowCount(len(filtered))

        for row, proc in enumerate(filtered):
            pid_item = NumericTableItem(str(proc.pid), float(proc.pid))
            pid_item.setData(Qt.ItemDataRole.UserRole, proc.pid)
            pid_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            name_item = QTableWidgetItem(proc.name)
            user_item = QTableWidgetItem(proc.username)

            status_item = QTableWidgetItem(proc.status.capitalize())
            if proc.status == "running":
                status_item.setForeground(QColor(self._palette.accent_emerald))
            elif proc.status == "stopped":
                status_item.setForeground(QColor(self._palette.accent_amber))
            elif proc.status == "zombie":
                status_item.setForeground(QColor(self._palette.accent_rose))

            cpu_item = NumericTableItem(f"{proc.cpu_percent:.1f}%", proc.cpu_percent)
            cpu_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if proc.cpu_percent >= 50.0:
                cpu_item.setForeground(QColor(self._palette.accent_rose))
            elif proc.cpu_percent >= 20.0:
                cpu_item.setForeground(QColor(self._palette.accent_amber))

            mem_text = f"{format_bytes(proc.memory_rss_bytes)} ({proc.memory_percent:.1f}%)"
            mem_item = NumericTableItem(mem_text, float(proc.memory_rss_bytes))
            mem_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            thr_item = NumericTableItem(str(proc.num_threads), float(proc.num_threads))
            thr_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            nice_item = NumericTableItem(str(proc.nice), float(proc.nice))
            nice_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            cmd_item = QTableWidgetItem(proc.cmdline)

            self.proc_table.setItem(row, self.COL_PID, pid_item)
            self.proc_table.setItem(row, self.COL_NAME, name_item)
            self.proc_table.setItem(row, self.COL_USER, user_item)
            self.proc_table.setItem(row, self.COL_STATUS, status_item)
            self.proc_table.setItem(row, self.COL_CPU, cpu_item)
            self.proc_table.setItem(row, self.COL_MEM, mem_item)
            self.proc_table.setItem(row, self.COL_THREADS, thr_item)
            self.proc_table.setItem(row, self.COL_NICE, nice_item)
            self.proc_table.setItem(row, self.COL_CMD, cmd_item)

        self.proc_table.setSortingEnabled(True)
        self.proc_table.sortByColumn(sort_col, sort_order)

        # Restore selection if PID is still present
        if selected_pid is not None:
            for row in range(self.proc_table.rowCount()):
                item = self.proc_table.item(row, self.COL_PID)
                if item and item.data(Qt.ItemDataRole.UserRole) == selected_pid:
                    self.proc_table.selectRow(row)
                    break

        self.proc_count_label.setText(
            f"Showing {len(filtered)} of {len(self._latest_processes)} processes"
        )

    def _update_storage_tab(self, snap: SystemSnapshot) -> None:
        self.sys_labels["load"].setText(
            f"{snap.load_avg[0]:.2f}  /  {snap.load_avg[1]:.2f}  /  {snap.load_avg[2]:.2f}"
        )
        if snap.swap_total > 0:
            self.sys_labels["swap"].setText(
                f"{format_bytes(snap.swap_used)} / {format_bytes(snap.swap_total)} ({snap.swap_percent:.1f}%)"
            )
        else:
            self.sys_labels["swap"].setText("No swap configured")

        partitions = self.monitor.list_partitions()
        self.disk_table.setRowCount(len(partitions))
        for row, part in enumerate(partitions):
            self.disk_table.setItem(row, 0, QTableWidgetItem(part.device))
            self.disk_table.setItem(row, 1, QTableWidgetItem(part.mountpoint))
            self.disk_table.setItem(row, 2, QTableWidgetItem(part.fstype))
            self.disk_table.setItem(row, 3, QTableWidgetItem(format_bytes(part.used_bytes)))
            self.disk_table.setItem(row, 4, QTableWidgetItem(format_bytes(part.free_bytes)))
            total_item = QTableWidgetItem(f"{format_bytes(part.total_bytes)} ({part.percent:.1f}%)")
            if part.percent >= 90.0:
                total_item.setForeground(QColor(self._palette.accent_rose))
            elif part.percent >= 75.0:
                total_item.setForeground(QColor(self._palette.accent_amber))
            self.disk_table.setItem(row, 5, total_item)

    def _get_selected_pid(self) -> Optional[int]:
        row = self.proc_table.currentRow()
        if row < 0:
            return None
        item = self.proc_table.item(row, self.COL_PID)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _on_proc_selection_changed(self) -> None:
        pid = self._get_selected_pid()
        self._selected_pid = pid
        has_sel = pid is not None and pid in self._latest_processes
        self.details_btn.setEnabled(has_sel)
        self.renice_btn.setEnabled(has_sel)
        self.pause_proc_btn.setEnabled(has_sel)
        self.end_btn.setEnabled(has_sel)
        self.kill_btn.setEnabled(has_sel)

        if has_sel and pid is not None:
            proc = self._latest_processes[pid]
            self.pause_proc_btn.setText("Resume" if proc.status == "stopped" else "Suspend")

    def _open_proc_context_menu(self, pos) -> None:
        pid = self._get_selected_pid()
        if pid is None or pid not in self._latest_processes:
            return
        proc = self._latest_processes[pid]

        menu = QMenu(self)
        act_details = QAction("Process Details", self)
        act_details.triggered.connect(self._show_selected_details)
        menu.addAction(act_details)

        menu.addSeparator()

        act_suspend = QAction("Resume Process" if proc.status == "stopped" else "Suspend Process", self)
        act_suspend.triggered.connect(self._suspend_or_resume_selected)
        menu.addAction(act_suspend)

        act_renice = QAction("Change Priority (Nice)...", self)
        act_renice.triggered.connect(self._renice_selected)
        menu.addAction(act_renice)

        menu.addSeparator()

        act_end = QAction("End Task (SIGTERM)", self)
        act_end.triggered.connect(lambda: self._terminate_selected(force=False))
        menu.addAction(act_end)

        act_kill = QAction("Force Kill (SIGKILL)", self)
        act_kill.triggered.connect(lambda: self._terminate_selected(force=True))
        menu.addAction(act_kill)

        menu.exec(self.proc_table.viewport().mapToGlobal(pos))

    def _show_selected_details(self) -> None:
        pid = self._get_selected_pid()
        if pid is None or pid not in self._latest_processes:
            return
        dlg = ProcessDetailsDialog(self._latest_processes[pid], self)
        dlg.exec()

    def _terminate_selected(self, force: bool = False) -> None:
        pid = self._get_selected_pid()
        if pid is None or pid not in self._latest_processes:
            return
        proc = self._latest_processes[pid]
        action_name = "Force Kill (SIGKILL)" if force else "End Task (SIGTERM)"
        reply = QMessageBox.question(
            self,
            f"Confirm {action_name}",
            f"Are you sure you want to {action_name.lower()} '{proc.name}' (PID {pid})?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        ok, msg = (
            self.monitor.kill_process(pid) if force else self.monitor.terminate_process(pid)
        )
        self.status_bar.showMessage(msg, 4000)
        if not ok:
            QMessageBox.warning(self, "Action Failed", msg)
        else:
            self.refresh_all()

    def _suspend_or_resume_selected(self) -> None:
        pid = self._get_selected_pid()
        if pid is None or pid not in self._latest_processes:
            return
        proc = self._latest_processes[pid]
        if proc.status == "stopped":
            ok, msg = self.monitor.resume_process(pid)
        else:
            ok, msg = self.monitor.suspend_process(pid)
        self.status_bar.showMessage(msg, 4000)
        if not ok:
            QMessageBox.warning(self, "Action Failed", msg)
        else:
            self.refresh_all()

    def _renice_selected(self) -> None:
        pid = self._get_selected_pid()
        if pid is None or pid not in self._latest_processes:
            return
        proc = self._latest_processes[pid]
        val, accepted = QInputDialog.getInt(
            self,
            "Change Process Priority",
            f"Enter nice value for '{proc.name}' (PID {pid})\n(-20 = highest priority, 19 = lowest):",
            value=proc.nice,
            min=-20,
            max=19,
        )
        if not accepted:
            return
        ok, msg = self.monitor.renice_process(pid, val)
        self.status_bar.showMessage(msg, 4000)
        if not ok:
            QMessageBox.warning(self, "Priority Change Failed", msg)
        else:
            self.refresh_all()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Xubuntu Task Manager")
    app.setDesktopFileName("xubuntu-task-manager")
    window = TaskManagerWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
