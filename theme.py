"""Elegant Dark & Light themes for Xubuntu Task Manager."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg_window: str
    bg_surface: str
    bg_elevated: str
    bg_hover: str
    bg_selected: str
    border: str
    border_subtle: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent_cyan: str
    accent_emerald: str
    accent_violet: str
    accent_amber: str
    accent_rose: str
    grid_line: str


DARK_PALETTE = ThemePalette(
    name="dark",
    bg_window="#0e1117",
    bg_surface="#161b24",
    bg_elevated="#1d2432",
    bg_hover="#232c3d",
    bg_selected="#1e3a5f",
    border="#262f40",
    border_subtle="#1e2533",
    text_primary="#f1f5f9",
    text_secondary="#94a3b8",
    text_muted="#64748b",
    accent_cyan="#38bdf8",
    accent_emerald="#34d399",
    accent_violet="#a78bfa",
    accent_amber="#fbbf24",
    accent_rose="#fb7185",
    grid_line="#262f40",
)

LIGHT_PALETTE = ThemePalette(
    name="light",
    bg_window="#f1f5f9",
    bg_surface="#ffffff",
    bg_elevated="#f8fafc",
    bg_hover="#e2e8f0",
    bg_selected="#dbeafe",
    border="#cbd5e1",
    border_subtle="#e2e8f0",
    text_primary="#0f172a",
    text_secondary="#475569",
    text_muted="#94a3b8",
    accent_cyan="#0284c7",
    accent_emerald="#059669",
    accent_violet="#7c3aed",
    accent_amber="#d97706",
    accent_rose="#e11d48",
    grid_line="#e2e8f0",
)


def get_palette(mode: str) -> ThemePalette:
    return LIGHT_PALETTE if mode == "light" else DARK_PALETTE


def get_stylesheet(p: ThemePalette) -> str:
    """Return a clean Qt StyleSheet for the given ThemePalette."""
    return f"""
    QMainWindow, QDialog {{
        background-color: {p.bg_window};
        color: {p.text_primary};
        font-family: "Inter", "Noto Sans", "Ubuntu", "DejaVu Sans", sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {p.text_primary};
    }}

    QFrame#HeaderBar {{
        background-color: {p.bg_surface};
        border-bottom: 1px solid {p.border};
    }}

    QLabel#AppTitle {{
        font-size: 17px;
        font-weight: 700;
        color: {p.text_primary};
        letter-spacing: -0.3px;
    }}

    QLabel#SubtitleLabel {{
        font-size: 12px;
        color: {p.text_secondary};
    }}

    QLabel#BadgeLabel {{
        background-color: {p.bg_elevated};
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 12px;
        color: {p.text_secondary};
    }}

    QFrame#Card {{
        background-color: {p.bg_surface};
        border: 1px solid {p.border};
        border-radius: 10px;
    }}

    QLabel#CardTitle {{
        font-size: 12px;
        font-weight: 600;
        color: {p.text_secondary};
        text-transform: uppercase;
        letter-spacing: 0.6px;
    }}

    QLabel#CardValue {{
        font-size: 22px;
        font-weight: 700;
        color: {p.text_primary};
    }}

    QLabel#CardSub {{
        font-size: 12px;
        color: {p.text_muted};
    }}

    QTabWidget::pane {{
        border: none;
        background-color: {p.bg_window};
    }}

    QTabBar {{
        background-color: transparent;
    }}

    QTabBar::tab {{
        background-color: transparent;
        color: {p.text_secondary};
        padding: 9px 18px;
        margin-right: 4px;
        border-bottom: 2px solid transparent;
        font-weight: 600;
        font-size: 13px;
    }}

    QTabBar::tab:hover {{
        color: {p.text_primary};
        background-color: {p.bg_elevated};
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
    }}

    QTabBar::tab:selected {{
        color: {p.accent_cyan};
        border-bottom: 2px solid {p.accent_cyan};
    }}

    QLineEdit {{
        background-color: {p.bg_surface};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 7px 12px;
        color: {p.text_primary};
        selection-background-color: {p.accent_cyan};
    }}

    QLineEdit:focus {{
        border: 1px solid {p.accent_cyan};
    }}

    QComboBox {{
        background-color: {p.bg_surface};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 6px 12px;
        color: {p.text_primary};
        min-height: 20px;
    }}

    QComboBox:hover {{
        border: 1px solid {p.accent_cyan};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {p.bg_surface};
        border: 1px solid {p.border};
        selection-background-color: {p.bg_selected};
        color: {p.text_primary};
        outline: 0;
    }}

    QPushButton {{
        background-color: {p.bg_elevated};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 7px 14px;
        color: {p.text_primary};
        font-weight: 600;
    }}

    QPushButton:hover {{
        background-color: {p.bg_hover};
        border-color: {p.text_muted};
    }}

    QPushButton:pressed {{
        background-color: {p.bg_selected};
    }}

    QPushButton:disabled {{
        color: {p.text_muted};
        background-color: {p.bg_surface};
        border-color: {p.border_subtle};
    }}

    QPushButton#PrimaryButton {{
        background-color: {p.accent_cyan};
        color: #0b1120;
        border: none;
    }}

    QPushButton#PrimaryButton:hover {{
        background-color: {p.accent_emerald};
    }}

    QPushButton#DangerButton {{
        background-color: transparent;
        color: {p.accent_rose};
        border: 1px solid {p.accent_rose};
    }}

    QPushButton#DangerButton:hover {{
        background-color: {p.accent_rose};
        color: #ffffff;
    }}

    QTableWidget, QTreeWidget {{
        background-color: {p.bg_surface};
        alternate-background-color: {p.bg_elevated};
        border: 1px solid {p.border};
        border-radius: 10px;
        gridline-color: {p.border_subtle};
        selection-background-color: {p.bg_selected};
        selection-color: {p.text_primary};
        outline: 0;
    }}

    QTableWidget::item {{
        padding: 6px 10px;
        border: none;
    }}

    QHeaderView::section {{
        background-color: {p.bg_elevated};
        color: {p.text_secondary};
        padding: 8px 10px;
        border: none;
        border-bottom: 1px solid {p.border};
        border-right: 1px solid {p.border_subtle};
        font-weight: 600;
        font-size: 12px;
    }}

    QHeaderView::section:hover {{
        color: {p.text_primary};
        background-color: {p.bg_hover};
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 2px;
    }}

    QScrollBar::handle:vertical {{
        background: {p.border};
        border-radius: 5px;
        min-height: 28px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {p.text_muted};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        height: 10px;
        margin: 2px;
    }}

    QScrollBar::handle:horizontal {{
        background: {p.border};
        border-radius: 5px;
        min-width: 28px;
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    QMenu {{
        background-color: {p.bg_surface};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 6px;
    }}

    QMenu::item {{
        padding: 7px 16px;
        border-radius: 5px;
    }}

    QMenu::item:selected {{
        background-color: {p.bg_selected};
    }}

    QStatusBar {{
        background-color: {p.bg_surface};
        border-top: 1px solid {p.border};
        color: {p.text_secondary};
        font-size: 12px;
    }}
    """
