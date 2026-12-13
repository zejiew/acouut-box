WHITE_MINIMAL_QSS = """
/* ── Global Base ─────────────────────────────────────────────────────── */
QWidget {
    background-color: #FFFFFF;
    color: #0F172A;
    font-family: "Microsoft YaHei UI", "Segoe UI", "PingFang SC", sans-serif;
    font-size: 13px;
}

QMainWindow {
    background-color: #FFFFFF;
}

/* ── Sidebar ─────────────────────────────────────────────────────────── */
#Sidebar {
    background-color: #FAFBFD;
    border-right: 1px solid #EEF2F6;
}

#Sidebar QLabel,
#Sidebar QWidget {
    background-color: transparent;
}

#AppTitle {
    font-size: 17px;
    font-weight: 700;
    color: #0F172A;
    letter-spacing: 0.5px;
}

#AppSubtitle {
    font-size: 11px;
    color: #94A3B8;
}

#SidebarSectionLabel {
    font-size: 11px;
    font-weight: 600;
    color: #94A3B8;
    padding-left: 10px;
    margin-top: 6px;
}

QListWidget#CategoryList {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 2px 0px;
}

QListWidget#CategoryList::item {
    height: 36px;
    padding: 0px 12px;
    margin: 2px 0px;
    border-radius: 8px;
    color: #475569;
    font-weight: 500;
}

QListWidget#CategoryList::item:hover {
    background-color: #F1F5F9;
    color: #0F172A;
}

QListWidget#CategoryList::item:selected {
    background-color: #FFFFFF;
    color: #0F172A;
    font-weight: 600;
    border: 1px solid #E2E8F0;
}

/* ── Top Toolbar ─────────────────────────────────────────────────────── */
#TopBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #F1F5F9;
}

#PageTitle {
    font-size: 16px;
    font-weight: 600;
    color: #0F172A;
}

#RecordCountBadge {
    background-color: #F1F5F9;
    color: #64748B;
    border-radius: 10px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
}

/* ── Inputs ──────────────────────────────────────────────────────────── */
QLineEdit, QPlainTextEdit, QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 7px 11px;
    color: #0F172A;
    selection-background-color: #DBEAFE;
    selection-color: #0F172A;
}

QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover {
    border-color: #CBD5E1;
}

QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    border: 1px solid #3B82F6;
    background-color: #FFFFFF;
}

QLineEdit#SearchInput {
    background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 7px 12px;
    min-height: 18px;
}

QLineEdit#SearchInput:focus {
    background-color: #FFFFFF;
    border: 1px solid #3B82F6;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 4px;
    outline: none;
    selection-background-color: #F1F5F9;
    selection-color: #0F172A;
}

/* ── Buttons ─────────────────────────────────────────────────────────── */
QPushButton {
    background-color: #FFFFFF;
    color: #334155;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #F8FAFC;
    border-color: #CBD5E1;
    color: #0F172A;
}

QPushButton:pressed {
    background-color: #F1F5F9;
}

QPushButton:disabled {
    background-color: #F8FAFC;
    color: #CBD5E1;
    border-color: #F1F5F9;
}

QPushButton#PrimaryButton {
    background-color: #111827;
    color: #FFFFFF;
    border: 1px solid #111827;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #1F2937;
    border-color: #1F2937;
}

QPushButton#PrimaryButton:pressed {
    background-color: #030712;
}

QPushButton#GhostButton {
    background-color: transparent;
    border: 1px solid transparent;
    color: #475569;
    text-align: left;
    padding: 8px 12px;
}

QPushButton#GhostButton:hover {
    background-color: #F1F5F9;
    color: #0F172A;
}

QPushButton#DangerButton {
    background-color: #FFFFFF;
    color: #DC2626;
    border: 1px solid #FECACA;
}

QPushButton#DangerButton:hover {
    background-color: #FEF2F2;
    border-color: #FCA5A5;
}

QPushButton#IconMiniButton {
    background-color: #FFFFFF;
    color: #475569;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    padding: 4px 9px;
    font-size: 12px;
}

QPushButton#IconMiniButton:hover {
    background-color: #F8FAFC;
    color: #0F172A;
    border-color: #CBD5E1;
}

QPushButton#ToggleActiveButton {
    background-color: #EFF6FF;
    color: #1D4ED8;
    border: 1px solid #BFDBFE;
}

QPushButton#ToggleActiveButton:hover {
    background-color: #DBEAFE;
}

/* ── Table ───────────────────────────────────────────────────────────── */
QTableWidget {
    background-color: #FFFFFF;
    border: none;
    gridline-color: transparent;
    outline: none;
    selection-background-color: #F8FAFC;
    selection-color: #0F172A;
}

QTableWidget::item {
    padding: 8px 12px;
    border-bottom: 1px solid #F1F5F9;
    color: #1E293B;
}

QTableWidget::item:selected {
    background-color: #F1F5F9;
    color: #0F172A;
}

QHeaderView::section {
    background-color: #FFFFFF;
    color: #64748B;
    font-weight: 600;
    font-size: 12px;
    padding: 10px 12px;
    border: none;
    border-bottom: 1px solid #E2E8F0;
    text-align: left;
}

QTableCornerButton::section {
    background-color: #FFFFFF;
    border: none;
    border-bottom: 1px solid #E2E8F0;
}

/* ── Empty State ─────────────────────────────────────────────────────── */
#EmptyStateTitle {
    font-size: 16px;
    font-weight: 600;
    color: #334155;
}

#EmptyStateDesc {
    font-size: 13px;
    color: #94A3B8;
}

/* ── Status Bar ──────────────────────────────────────────────────────── */
#BottomBar {
    background-color: #FFFFFF;
    border-top: 1px solid #F1F5F9;
}

#StatusHint {
    font-size: 12px;
    color: #94A3B8;
}

/* ── Menus & Dialogs ─────────────────────────────────────────────────── */
QMenu {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 5px;
}

QMenu::item {
    padding: 7px 20px 7px 12px;
    border-radius: 6px;
    color: #1E293B;
}

QMenu::item:selected {
    background-color: #F1F5F9;
    color: #0F172A;
}

QMenu::separator {
    height: 1px;
    background-color: #F1F5F9;
    margin: 4px 8px;
}

QDialog {
    background-color: #FFFFFF;
}

QScrollArea {
    background-color: #FFFFFF;
    border: none;
}

QCheckBox {
    spacing: 8px;
    color: #334155;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #CBD5E1;
    background-color: #FFFFFF;
}

QCheckBox::indicator:checked {
    background-color: #111827;
    border-color: #111827;
}

/* ── Scrollbars ──────────────────────────────────────────────────────── */
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: #E2E8F0;
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #CBD5E1;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
    height: 0px;
}

QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 2px;
}

QScrollBar::handle:horizontal {
    background: #E2E8F0;
    border-radius: 4px;
    min-width: 28px;
}

QScrollBar::handle:horizontal:hover {
    background: #CBD5E1;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
    width: 0px;
}
"""
