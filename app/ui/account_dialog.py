import secrets
import string
import webbrowser
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.database import AccountRecord, ColumnDef


def generate_password(length: int = 16) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*_-+"
    while True:
        pwd = "".join(secrets.choice(alphabet) for _ in range(length))
        if (
            any(c.islower() for c in pwd)
            and any(c.isupper() for c in pwd)
            and any(c.isdigit() for c in pwd)
        ):
            return pwd


class AccountDialog(QDialog):
    """Modal dialog for creating or editing an account record with dynamic columns."""

    def __init__(
        self,
        columns: List[ColumnDef],
        categories: List[str],
        record: Optional[AccountRecord] = None,
        default_category: str = "常用",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.columns = columns
        self.record = record
        self._inputs: Dict[str, QWidget] = {}

        self.setWindowTitle("编辑账号" if record else "新建账号")
        self.setMinimumSize(540, 520)
        self.resize(560, 600)
        self.setModal(True)

        self._build_ui(categories, default_category)

    def _build_ui(self, categories: List[str], default_category: str) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(16)

        # Header
        header_box = QVBoxLayout()
        header_box.setSpacing(4)
        title = QLabel("编辑账号记录" if self.record else "新建账号记录")
        title.setStyleSheet("font-size: 17px; font-weight: 700; color: #0F172A;")
        subtitle = QLabel("填写账号、密码、域名、Token 或你的自定义字段")
        subtitle.setStyleSheet("font-size: 12px; color: #94A3B8;")
        header_box.addWidget(title)
        header_box.addWidget(subtitle)
        root.addLayout(header_box)

        # Scrollable form area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        form_container = QWidget()
        form_layout = QVBoxLayout(form_container)
        form_layout.setContentsMargins(0, 4, 8, 4)
        form_layout.setSpacing(14)

        # Category field
        cat_block = QVBoxLayout()
        cat_block.setSpacing(6)
        cat_label = QLabel("分类")
        cat_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569;")
        self.category_combo = QComboBox()
        self.category_combo.setEditable(True)
        self.category_combo.addItems(categories)
        current_cat = self.record.category if self.record else (
            default_category if default_category and default_category != "全部" else "常用"
        )
        self.category_combo.setCurrentText(current_cat)
        cat_block.addWidget(cat_label)
        cat_block.addWidget(self.category_combo)
        form_layout.addLayout(cat_block)

        # Dynamic column fields
        existing_data = self.record.data if self.record else {}
        for col in self.columns:
            value = existing_data.get(col.key, "")
            block = QVBoxLayout()
            block.setSpacing(6)

            lbl_row = QHBoxLayout()
            lbl = QLabel(col.name)
            lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569;")
            lbl_row.addWidget(lbl)
            if not col.is_visible:
                hidden_tag = QLabel("表格中已隐藏")
                hidden_tag.setStyleSheet(
                    "font-size: 11px; color: #94A3B8; background: #F8FAFC; "
                    "padding: 1px 6px; border-radius: 4px;"
                )
                lbl_row.addWidget(hidden_tag)
            lbl_row.addStretch()
            block.addLayout(lbl_row)

            if col.col_type == "multiline":
                editor = QPlainTextEdit()
                editor.setPlainText(value)
                editor.setPlaceholderText(f"输入{col.name}...")
                editor.setFixedHeight(84)
                block.addWidget(editor)
                self._inputs[col.key] = editor
            else:
                row_layout = QHBoxLayout()
                row_layout.setSpacing(6)

                line = QLineEdit()
                line.setText(value)
                line.setPlaceholderText(f"输入{col.name}...")
                if col.col_type == "secret":
                    line.setEchoMode(QLineEdit.EchoMode.Password)
                row_layout.addWidget(line, 1)

                if col.col_type == "secret":
                    toggle_btn = QPushButton("显示")
                    toggle_btn.setObjectName("IconMiniButton")
                    toggle_btn.setFixedHeight(34)
                    toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)

                    def make_toggle(le: QLineEdit, btn: QPushButton):
                        def _toggle() -> None:
                            if le.echoMode() == QLineEdit.EchoMode.Password:
                                le.setEchoMode(QLineEdit.EchoMode.Normal)
                                btn.setText("隐藏")
                            else:
                                le.setEchoMode(QLineEdit.EchoMode.Password)
                                btn.setText("显示")
                        return _toggle

                    toggle_btn.clicked.connect(make_toggle(line, toggle_btn))
                    row_layout.addWidget(toggle_btn)

                    gen_btn = QPushButton("生成")
                    gen_btn.setObjectName("IconMiniButton")
                    gen_btn.setFixedHeight(34)
                    gen_btn.setToolTip("生成 16 位强随机密码")
                    gen_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                    gen_btn.clicked.connect(lambda _=False, le=line: le.setText(generate_password()))
                    row_layout.addWidget(gen_btn)

                elif col.col_type == "url":
                    open_btn = QPushButton("打开")
                    open_btn.setObjectName("IconMiniButton")
                    open_btn.setFixedHeight(34)
                    open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                    open_btn.clicked.connect(lambda _=False, le=line: self._open_url(le.text()))
                    row_layout.addWidget(open_btn)

                copy_btn = QPushButton("复制")
                copy_btn.setObjectName("IconMiniButton")
                copy_btn.setFixedHeight(34)
                copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                copy_btn.clicked.connect(lambda _=False, le=line, b=copy_btn: self._copy_text(le.text(), b))
                row_layout.addWidget(copy_btn)

                block.addLayout(row_layout)
                self._inputs[col.key] = line

            form_layout.addLayout(block)

        form_layout.addStretch()
        scroll.setWidget(form_container)
        root.addWidget(scroll, 1)

        # Footer divider & buttons
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("background-color: #F1F5F9; max-height: 1px; border: none;")
        root.addWidget(divider)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.setMinimumWidth(84)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("保存")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setMinimumWidth(96)
        save_btn.setDefault(True)
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._on_save)

        footer.addWidget(cancel_btn)
        footer.addWidget(save_btn)
        root.addLayout(footer)

    def _copy_text(self, text: str, btn: QPushButton) -> None:
        if not text:
            return
        QGuiApplication.clipboard().setText(text)
        btn.setText("已复制")
        from PySide6.QtCore import QTimer
        QTimer.singleShot(1200, lambda: btn.setText("复制"))

    def _open_url(self, url: str) -> None:
        url = url.strip()
        if not url:
            return
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        webbrowser.open(url)

    def _on_save(self) -> None:
        _, data = self.get_result()
        if not any(v.strip() for v in data.values()):
            QMessageBox.warning(self, "提示", "请至少填写一项信息后再保存。")
            return
        self.accept()

    def get_result(self) -> Tuple[str, Dict[str, str]]:
        category = self.category_combo.currentText().strip() or "常用"
        data: Dict[str, str] = {}
        for key, widget in self._inputs.items():
            if isinstance(widget, QPlainTextEdit):
                data[key] = widget.toPlainText().strip()
            elif isinstance(widget, QLineEdit):
                data[key] = widget.text().strip()
        return category, data
