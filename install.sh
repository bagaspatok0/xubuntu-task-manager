#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${APP_DIR}/.venv"
DESKTOP_DST="${HOME}/.local/share/applications/xubuntu-task-manager.desktop"

echo "==> Setting up Xubuntu Task Manager in ${APP_DIR}"

# Ensure python3-venv / pip and Qt6 X11 runtime dependencies are available on Debian/Ubuntu/Xubuntu
if ! python3 -c "import ensurepip" >/dev/null 2>&1; then
    echo "==> Installing python3-venv (requires sudo)..."
    sudo apt-get update -qq
    sudo apt-get install -y python3-venv python3-pip
fi

if command -v dpkg >/dev/null 2>&1; then
    if ! dpkg -s libxcb-cursor0 >/dev/null 2>&1; then
        echo "==> Installing libxcb-cursor0 for PyQt6 on X11/XFCE (requires sudo)..."
        sudo apt-get update -qq
        sudo apt-get install -y libxcb-cursor0
    fi
fi

# Recreate venv if incomplete (e.g. missing bin/pip from an earlier failed run)
if [ ! -x "${VENV_DIR}/bin/pip" ]; then
    rm -rf "${VENV_DIR}"
    python3 -m venv "${VENV_DIR}"
fi

"${VENV_DIR}/bin/python3" -m pip install --upgrade pip --quiet
"${VENV_DIR}/bin/python3" -m pip install -r "${APP_DIR}/requirements.txt" --quiet

mkdir -p "$(dirname "${DESKTOP_DST}")"
sed "s|/home/antigravity/xubuntu-task-manager|${APP_DIR}|g" \
    "${APP_DIR}/xubuntu-task-manager.desktop" > "${DESKTOP_DST}"
chmod +x "${DESKTOP_DST}"

echo "==> Installed! You can launch 'Xubuntu Task Manager' from the XFCE Applications Menu,"
echo "    or run: ${VENV_DIR}/bin/python3 ${APP_DIR}/app.py"
