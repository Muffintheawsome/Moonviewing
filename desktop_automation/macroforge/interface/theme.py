"""Colours and the application style sheet (dark by default, light on request)."""
from __future__ import annotations

PALETTES = {
    "dark": {
        "bg": "#0e1117", "surface": "#161b24", "surface2": "#1e2531", "line": "#2a3344",
        "text": "#e8ebf2", "muted": "#8f9ab0", "accent": "#4c8dff", "accent_text": "#ffffff",
        "go": "#22c55e", "go_text": "#04210f", "stop": "#ef4444", "stop_text": "#ffffff",
        "warn": "#f59e0b", "sidebar": "#0a0d13", "select": "#23406e",
    },
    "light": {
        "bg": "#f2f4f8", "surface": "#ffffff", "surface2": "#eef1f6", "line": "#d6dce8",
        "text": "#141824", "muted": "#5d6880", "accent": "#2f6df0", "accent_text": "#ffffff",
        "go": "#16a34a", "go_text": "#ffffff", "stop": "#dc2626", "stop_text": "#ffffff",
        "warn": "#d97706", "sidebar": "#e4e8f0", "select": "#cfe0ff",
    },
}


def palette(theme: str) -> dict:
    return PALETTES.get(theme, PALETTES["dark"])


def stylesheet(theme: str) -> str:
    c = palette(theme)
    return f"""
* {{ font-family: 'Segoe UI', 'Inter', 'Noto Sans', 'DejaVu Sans', sans-serif; font-size: 13px; }}
QWidget {{ background: {c['bg']}; color: {c['text']}; }}
QMainWindow, QDialog {{ background: {c['bg']}; }}
QLabel {{ background: transparent; }}
QLabel#pageTitle {{ font-size: 24px; font-weight: 700; }}
QLabel#pageSubtitle, QLabel[muted="true"] {{ color: {c['muted']}; }}
QLabel[heading="true"] {{ font-size: 11px; font-weight: 700; color: {c['muted']}; letter-spacing: 1px; }}
QLabel[bad="true"] {{ color: {c['stop']}; }}
QLabel[warn="true"] {{ color: {c['warn']}; }}

QFrame#card, QGroupBox {{ background: {c['surface']}; border: 1px solid {c['line']}; border-radius: 12px; }}
QGroupBox {{ margin-top: 14px; padding: 14px 12px 10px 12px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; color: {c['muted']}; background: {c['bg']}; }}
QFrame#card QLabel, QGroupBox QLabel, QGroupBox QCheckBox, QFrame#card QCheckBox {{ background: transparent; }}

QFrame#sidebar {{ background: {c['sidebar']}; border: none; border-right: 1px solid {c['line']}; }}
QFrame#sidebar QLabel {{ background: transparent; }}
QPushButton#nav {{ background: transparent; color: {c['muted']}; text-align: left; padding: 11px 16px;
  border: none; border-radius: 10px; font-size: 14px; font-weight: 600; margin: 2px 10px; }}
QPushButton#nav:hover {{ background: {c['surface2']}; color: {c['text']}; }}
QPushButton#nav:checked {{ background: {c['select']}; color: {c['text']}; }}

QPushButton {{ background: {c['surface2']}; border: 1px solid {c['line']}; border-radius: 8px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {c['accent']}; }}
QPushButton:pressed {{ background: {c['select']}; }}
QPushButton:disabled {{ color: {c['muted']}; background: {c['surface']}; border-color: {c['line']}; }}
QPushButton[kind="primary"] {{ background: {c['accent']}; color: {c['accent_text']}; border: none; font-weight: 600; }}
QPushButton[kind="primary"]:disabled {{ background: {c['surface2']}; color: {c['muted']}; }}
QPushButton[kind="go"] {{ background: {c['go']}; color: {c['go_text']}; border: none; font-weight: 800;
  font-size: 18px; border-radius: 14px; padding: 18px 28px; }}
QPushButton[kind="go"]:disabled {{ background: {c['surface2']}; color: {c['muted']}; }}
QPushButton[kind="stop"] {{ background: {c['stop']}; color: {c['stop_text']}; border: none; font-weight: 800;
  font-size: 18px; border-radius: 14px; padding: 18px 28px; }}
QPushButton[kind="stop"]:disabled {{ background: {c['surface2']}; color: {c['muted']}; }}
QPushButton[kind="warn"] {{ background: {c['warn']}; color: #1a1200; border: none; font-weight: 700; border-radius: 10px; }}
QPushButton[kind="warn"]:disabled {{ background: {c['surface2']}; color: {c['muted']}; }}
QPushButton[kind="danger"] {{ color: {c['stop']}; }}
QToolButton {{ background: {c['surface2']}; border: 1px solid {c['line']}; border-radius: 8px; padding: 6px 12px; }}
QToolButton:hover {{ border-color: {c['accent']}; }}
QToolButton::menu-indicator {{ image: none; width: 0; }}

QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox, QKeySequenceEdit {{
  background: {c['surface2']}; border: 1px solid {c['line']}; border-radius: 8px; padding: 6px 8px;
  selection-background-color: {c['accent']}; selection-color: #ffffff; }}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {c['accent']}; }}
QLineEdit:read-only {{ color: {c['muted']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['line']};
  selection-background-color: {c['select']}; selection-color: {c['text']}; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 16px; border: none; }}

QListWidget, QTreeWidget, QTableWidget {{ background: {c['surface']}; border: 1px solid {c['line']}; border-radius: 10px;
  outline: none; padding: 4px; }}
QListWidget::item {{ padding: 7px 8px; border-radius: 6px; }}
QListWidget::item:selected {{ background: {c['select']}; color: {c['text']}; }}
QListWidget::item:hover:!selected {{ background: {c['surface2']}; }}

QProgressBar {{ background: {c['surface2']}; border: none; border-radius: 6px; height: 12px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 6px; }}

QCheckBox {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid {c['line']}; background: {c['surface2']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}

QSlider::groove:horizontal {{ height: 6px; background: {c['surface2']}; border-radius: 3px; border: 1px solid {c['line']}; }}
QSlider::sub-page:horizontal {{ background: {c['accent']}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {c['accent']}; width: 20px; height: 20px; margin: -8px 0; border-radius: 10px; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['line']}; border-radius: 5px; min-height: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['line']}; border-radius: 5px; min-width: 28px; }}

QStatusBar {{ background: {c['sidebar']}; color: {c['muted']}; border-top: 1px solid {c['line']}; }}
QToolTip {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['line']}; padding: 4px 6px; }}
QMenu {{ background: {c['surface']}; border: 1px solid {c['line']}; padding: 6px; border-radius: 8px; }}
QMenu::item {{ padding: 6px 22px; border-radius: 5px; }}
QMenu::item:selected {{ background: {c['select']}; }}
QMenu::separator {{ height: 1px; background: {c['line']}; margin: 5px 8px; }}
QMessageBox {{ background: {c['bg']}; }}
QSplitter::handle {{ background: transparent; }}
"""
