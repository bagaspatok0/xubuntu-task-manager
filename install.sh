#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${APP_DIR}/.venv"
DESKTOP_DST="${HOME}/.local/share/applications/xubuntu-task-manager.desktop"

echo "==> Setting up Xubuntu Task Manager in ${APP_DIR}"

if [ ! -d "${VENV_DIR}" ]; then
    python3 -m venv "${VENV_DIR}"
fi

"${VENV_DIR}/bin/pip" install --upgrade pip --quiet
"${VENV_DIR}/bin/pip" install -r "${APP_DIR}/requirements.txt" --quiet

mkdir -p "$(dirname "${DESKTOP_DST}")"
sed "s|/home/antigravity/xubuntu-task-manager|${APP_DIR}|g" \
    "${APP_DIR}/xubuntu-task-manager.desktop" > "${DESKTOP_DST}"
chmod +x "${DESKTOP_DST}"

echo "==> Installed! You can launch 'Xubuntu Task Manager' from the XFCE Applications Menu,"
echo "    or run: ${VENV_DIR}/bin/python3 ${APP_DIR}/app.py"
