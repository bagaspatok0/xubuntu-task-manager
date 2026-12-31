# Xubuntu Task Manager

Task Manager modern dan elegan untuk Linux (dirancang khusus untuk **Xubuntu / XFCE**) menggunakan **Python + PyQt6 + psutil**.

## Fitur Utama

- **Desain Elegan (Dark & Light Mode)**: Tema default *Obsidian Slate* (dark mode) dengan tombol switch ke *Xubuntu Light Mode*.
- **KPI Cards + Live Sparklines**: Ringkasan CPU, Memory, Network I/O, dan jumlah proses/thread secara real-time.
- **Tab Processes**:
  - Pencarian instan (`Ctrl+F`) berdasarkan nama, PID, user, atau command line.
  - Filter cepat: *All Processes*, *My Processes*, dan *Active (CPU > 0%)*.
  - Sorting numerik akurat pada kolom PID, CPU %, Memory, Threads, dan Nice.
  - Aksi proses lengkap (klik kanan atau tombol bawah): **End Task (`SIGTERM`)**, **Force Kill (`SIGKILL`)**, **Suspend/Resume (`SIGSTOP`/`SIGCONT`)**, **Change Priority (`nice`)**, dan **Process Details**.
- **Tab Performance**:
  - Grafik area real-time dengan antialiasing untuk **CPU**, **Memory**, **Network (Down/Up)**, dan **Disk I/O (Read/Write)**.
  - Grid utilisasi per-core CPU dengan indikator warna otomatis.
- **Tab Storage & System**:
  - Informasi OS, Kernel, Hostname, CPU Model, Load Average, Swap, serta daftar partisi disk.

## Cara Menjalankan di Xubuntu

```bash
cd xubuntu-task-manager
chmod +x install.sh
./install.sh
```

Atau jalankan langsung:

```bash
./.venv/bin/python3 app.py
```

Setelah menjalankan `./install.sh`, aplikasi juga akan muncul di **XFCE Applications Menu → System → Xubuntu Task Manager**.
