"""System and process monitoring backend for Xubuntu Task Manager."""

from __future__ import annotations

import os
import platform
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional, Tuple

import psutil


@dataclass
class ProcessInfo:
    """Snapshot of a single OS process."""

    pid: int
    ppid: int
    name: str
    username: str
    status: str
    cpu_percent: float
    memory_percent: float
    memory_rss_bytes: int
    num_threads: int
    nice: int
    cmdline: str
    create_time: float


@dataclass
class DiskPartitionInfo:
    """Snapshot of a mounted filesystem."""

    device: str
    mountpoint: str
    fstype: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    percent: float


@dataclass
class SystemSnapshot:
    """Complete system metrics snapshot at a point in time."""

    timestamp: float
    cpu_total: float
    cpu_per_core: List[float]
    cpu_freq_mhz: float
    load_avg: Tuple[float, float, float]
    mem_total: int
    mem_used: int
    mem_available: int
    mem_cached: int
    mem_percent: float
    swap_total: int
    swap_used: int
    swap_percent: float
    net_rx_bytes_sec: float
    net_tx_bytes_sec: float
    disk_read_bytes_sec: float
    disk_write_bytes_sec: float
    uptime_seconds: float
    process_count: int
    thread_count: int


def format_bytes(num_bytes: float, per_sec: bool = False) -> str:
    """Format byte counts into human-readable units."""
    suffix = "/s" if per_sec else ""
    value = max(0.0, float(num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{int(value)} {unit}{suffix}"
            return f"{value:.1f} {unit}{suffix}"
        value /= 1024.0
    return f"{value:.1f} TB{suffix}"


def format_uptime(seconds: float) -> str:
    """Format uptime seconds into a concise string like '2d 04h 15m'."""
    total_secs = max(0, int(seconds))
    days, rem = divmod(total_secs, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours:02d}h {minutes:02d}m"
    if hours > 0:
        return f"{hours}h {minutes:02d}m {secs:02d}s"
    return f"{minutes}m {secs:02d}s"


def get_os_pretty_name() -> str:
    """Read PRETTY_NAME from /etc/os-release if available."""
    try:
        with open("/etc/os-release", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return f"{platform.system()} {platform.release()}"


def get_cpu_model() -> str:
    """Read CPU model name from /proc/cpuinfo on Linux."""
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


class SystemMonitor:
    """Collects system metrics, rolling histories, and process information."""

    def __init__(self, history_len: int = 60) -> None:
        self.history_len = history_len
        self.cpu_history: Deque[float] = deque([0.0] * history_len, maxlen=history_len)
        self.mem_history: Deque[float] = deque([0.0] * history_len, maxlen=history_len)
        self.net_rx_history: Deque[float] = deque([0.0] * history_len, maxlen=history_len)
        self.net_tx_history: Deque[float] = deque([0.0] * history_len, maxlen=history_len)
        self.disk_read_history: Deque[float] = deque([0.0] * history_len, maxlen=history_len)
        self.disk_write_history: Deque[float] = deque([0.0] * history_len, maxlen=history_len)

        self._last_time: float = time.monotonic()
        self._last_net = psutil.net_io_counters()
        self._last_disk = self._safe_disk_io()
        # Prime cpu_percent measurements so first real read is accurate.
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)

        self.os_name = get_os_pretty_name()
        self.cpu_model = get_cpu_model()
        self.hostname = platform.node()
        self.kernel = platform.release()
        self.arch = platform.machine()
        self.current_user = self._detect_current_user()

    @staticmethod
    def _detect_current_user() -> str:
        try:
            return os.getlogin()
        except OSError:
            return os.environ.get("USER", "")

    @staticmethod
    def _safe_disk_io():
        try:
            return psutil.disk_io_counters()
        except Exception:
            return None

    def sample(self) -> SystemSnapshot:
        """Sample current system metrics and append to rolling histories."""
        now = time.monotonic()
        elapsed = max(0.1, now - self._last_time)
        self._last_time = now

        cpu_total = psutil.cpu_percent(interval=None)
        cpu_per_core = psutil.cpu_percent(interval=None, percpu=True)
        freq = psutil.cpu_freq()
        cpu_freq_mhz = freq.current if freq else 0.0

        try:
            load_avg = os.getloadavg()
        except OSError:
            load_avg = (0.0, 0.0, 0.0)

        vm = psutil.virtual_memory()
        swap = psutil.swap_memory()
        cached = getattr(vm, "cached", 0) + getattr(vm, "buffers", 0)

        net_now = psutil.net_io_counters()
        if net_now and self._last_net:
            net_rx = max(0.0, (net_now.bytes_recv - self._last_net.bytes_recv) / elapsed)
            net_tx = max(0.0, (net_now.bytes_sent - self._last_net.bytes_sent) / elapsed)
        else:
            net_rx, net_tx = 0.0, 0.0
        self._last_net = net_now

        disk_now = self._safe_disk_io()
        if disk_now and self._last_disk:
            disk_read = max(0.0, (disk_now.read_bytes - self._last_disk.read_bytes) / elapsed)
            disk_write = max(0.0, (disk_now.write_bytes - self._last_disk.write_bytes) / elapsed)
        else:
            disk_read, disk_write = 0.0, 0.0
        self._last_disk = disk_now

        uptime_seconds = max(0.0, time.time() - psutil.boot_time())

        pids = psutil.pids()
        process_count = len(pids)
        thread_count = 0
        for p in psutil.process_iter(["num_threads"]):
            try:
                t = p.info.get("num_threads")
                if t:
                    thread_count += t
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        self.cpu_history.append(cpu_total)
        self.mem_history.append(vm.percent)
        self.net_rx_history.append(net_rx)
        self.net_tx_history.append(net_tx)
        self.disk_read_history.append(disk_read)
        self.disk_write_history.append(disk_write)

        return SystemSnapshot(
            timestamp=time.time(),
            cpu_total=cpu_total,
            cpu_per_core=cpu_per_core,
            cpu_freq_mhz=cpu_freq_mhz,
            load_avg=load_avg,
            mem_total=vm.total,
            mem_used=vm.used,
            mem_available=vm.available,
            mem_cached=cached,
            mem_percent=vm.percent,
            swap_total=swap.total,
            swap_used=swap.used,
            swap_percent=swap.percent,
            net_rx_bytes_sec=net_rx,
            net_tx_bytes_sec=net_tx,
            disk_read_bytes_sec=disk_read,
            disk_write_bytes_sec=disk_write,
            uptime_seconds=uptime_seconds,
            process_count=process_count,
            thread_count=thread_count,
        )

    def list_processes(self) -> List[ProcessInfo]:
        """Collect current running processes safely."""
        processes: List[ProcessInfo] = []
        attrs = [
            "pid",
            "ppid",
            "name",
            "username",
            "status",
            "cpu_percent",
            "memory_percent",
            "memory_info",
            "num_threads",
            "nice",
            "cmdline",
            "create_time",
        ]
        for proc in psutil.process_iter(attrs=attrs):
            try:
                info = proc.info
                mem_info = info.get("memory_info")
                rss = mem_info.rss if mem_info else 0
                cmdline_list = info.get("cmdline") or []
                cmdline = " ".join(cmdline_list) if cmdline_list else (info.get("name") or "")
                processes.append(
                    ProcessInfo(
                        pid=info["pid"],
                        ppid=info.get("ppid") or 0,
                        name=info.get("name") or "unknown",
                        username=info.get("username") or "?",
                        status=info.get("status") or "unknown",
                        cpu_percent=float(info.get("cpu_percent") or 0.0),
                        memory_percent=float(info.get("memory_percent") or 0.0),
                        memory_rss_bytes=int(rss),
                        num_threads=int(info.get("num_threads") or 0),
                        nice=int(info.get("nice") or 0),
                        cmdline=cmdline,
                        create_time=float(info.get("create_time") or 0.0),
                    )
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return processes

    @staticmethod
    def list_partitions() -> List[DiskPartitionInfo]:
        """List mounted physical/virtual partitions with usage stats."""
        partitions: List[DiskPartitionInfo] = []
        seen_mounts = set()
        for part in psutil.disk_partitions(all=False):
            if part.mountpoint in seen_mounts:
                continue
            if part.fstype in ("squashfs", "tmpfs", "devtmpfs", "overlay"):
                continue
            try:
                usage = psutil.disk_usage(part.mountpoint)
            except (PermissionError, OSError):
                continue
            seen_mounts.add(part.mountpoint)
            partitions.append(
                DiskPartitionInfo(
                    device=part.device,
                    mountpoint=part.mountpoint,
                    fstype=part.fstype,
                    total_bytes=usage.total,
                    used_bytes=usage.used,
                    free_bytes=usage.free,
                    percent=usage.percent,
                )
            )
        return partitions

    @staticmethod
    def terminate_process(pid: int) -> Tuple[bool, str]:
        """Send SIGTERM to a process."""
        try:
            proc = psutil.Process(pid)
            proc.terminate()
            return True, f"Sent SIGTERM to PID {pid}."
        except psutil.NoSuchProcess:
            return False, f"Process {pid} no longer exists."
        except psutil.AccessDenied:
            return False, f"Permission denied terminating PID {pid}."
        except Exception as exc:
            return False, str(exc)

    @staticmethod
    def kill_process(pid: int) -> Tuple[bool, str]:
        """Send SIGKILL to a process."""
        try:
            proc = psutil.Process(pid)
            proc.kill()
            return True, f"Sent SIGKILL to PID {pid}."
        except psutil.NoSuchProcess:
            return False, f"Process {pid} no longer exists."
        except psutil.AccessDenied:
            return False, f"Permission denied killing PID {pid}."
        except Exception as exc:
            return False, str(exc)

    @staticmethod
    def suspend_process(pid: int) -> Tuple[bool, str]:
        """Pause a process (SIGSTOP)."""
        try:
            proc = psutil.Process(pid)
            proc.suspend()
            return True, f"Paused PID {pid}."
        except psutil.NoSuchProcess:
            return False, f"Process {pid} no longer exists."
        except psutil.AccessDenied:
            return False, f"Permission denied pausing PID {pid}."
        except Exception as exc:
            return False, str(exc)

    @staticmethod
    def resume_process(pid: int) -> Tuple[bool, str]:
        """Resume a paused process (SIGCONT)."""
        try:
            proc = psutil.Process(pid)
            proc.resume()
            return True, f"Resumed PID {pid}."
        except psutil.NoSuchProcess:
            return False, f"Process {pid} no longer exists."
        except psutil.AccessDenied:
            return False, f"Permission denied resuming PID {pid}."
        except Exception as exc:
            return False, str(exc)

    @staticmethod
    def renice_process(pid: int, nice_value: int) -> Tuple[bool, str]:
        """Change process nice priority (-20 to 19)."""
        try:
            proc = psutil.Process(pid)
            proc.nice(nice_value)
            return True, f"Set nice={nice_value} for PID {pid}."
        except psutil.NoSuchProcess:
            return False, f"Process {pid} no longer exists."
        except psutil.AccessDenied:
            return False, f"Permission denied changing priority for PID {pid} (may require root)."
        except Exception as exc:
            return False, str(exc)
