"""Shared palette aligned with derkyzer.com."""

from PySide6.QtGui import QColor

BG = QColor(7, 9, 13, 224)
SURFACE = QColor(12, 16, 22, 236)
SURFACE_SOFT = QColor(17, 22, 31, 210)
BORDER = QColor(255, 255, 255, 42)
TEXT = QColor(242, 246, 250)
TEXT_MUTED = QColor(139, 155, 173)

CYAN = QColor(0, 255, 255)
MAGENTA = QColor(255, 0, 255)
YELLOW = QColor(255, 255, 0)
ALERT = QColor(255, 79, 109)

MENU_QSS = """
QMenu {
    background-color: #0c1016;
    color: #d8e1ea;
    border: 1px solid rgba(255, 255, 255, 0.22);
    padding: 4px 0px;
    font-family: "JetBrains Mono", Consolas, monospace;
    font-size: 11px;
}
QMenu::item {
    padding: 6px 18px;
}
QMenu::item:selected {
    background-color: rgba(0, 255, 255, 0.16);
    color: #00ffff;
}
QMenu::separator {
    height: 1px;
    background: rgba(255, 255, 255, 0.12);
    margin: 4px 8px;
}
"""
