from typing import Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.database import COLUMN_TYPES, ColumnDef, Database


class ColumnManagerDialog(QDialog):
    """Dialog to add, rename, reorder, toggle visibility, and delete custom columns."""

    def __init__(self, db: Database, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db = db
        self.changed = False
        self._row_widgets: List[Dict] = []

        self.setWindowTitle("自定义列管理")
        self.setMinimumSize(640, 520)
        self.resize(680, 560)
        self.setModal(True)

        self._build_ui()
        self._load_columns()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(16)

        # Header
        header = QVBoxLayout()
        header.setSpacing(4)
        title = QLabel("自定义列管理")
        title.setStyleSheet("font-size: 17px; font-weight: 700; color: #0F172A;")
        desc = QLabel("自由新增记录字段（如 2FA 密钥、绑定手机、到期时间、服务器 IP），支持调整顺序与显示状态")
        desc.setStyleSheet("font-size: 12px; color: #94A3B8;")
        header.addWidget(title)
        header.addWidget(desc)
        root.addLayout(header)

        # Add new column card
        add_card = QFrame()
        add_card.setStyleSheet(
            """
            QFrame {
                background-color: #FAFBFD;
                border: 1px solid #E2E8F0;
                border-radius: 10px;
            }
            QLabel {
                background: transparent;
                border: none;
            }
            """
        )
        add_layout = QHBoxLayout(add_card)
        add_layout.setContentsMargins(14, 12, 14, 12)
        add_layout.setSpacing(10)

        self.new_name_input = QLineEdit()
        self.new_name_input.setPlaceholderText("输入新列名称，例如：绑定手机、2FA密钥、到期日...")
        self.new_name_input.returnPressed.connect(self._on_add_column)

        self.new_type_combo = QComboBox()
        for type_key, type_label in COLUMN_TYPES.items():
            self.new_type_combo.addItem(type_label, type_key)
        self.new_type_combo.setMinimumWidth(160)

        add_btn = QPushButton("+ 添加列")
        add_btn.setObjectName("PrimaryButton")
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self._on_add_column)

        add_layout.addWidget(self.new_name_input, 1)
        add_layout.addWidget(self.new_type_combo)
        add_layout.addWidget(add_btn)
        root.addWidget(add_card)

        # Column headers
        hdr_row = QHBoxLayout()
        hdr_row.setContentsMargins(10, 0, 10, 0)
        hdr_row.setSpacing(10)
        for text, width in [("显示", 46), ("列名称", 0), ("字段类型", 160), ("排序与操作", 136)]:
            lbl = QLabel(text)
            lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #94A3B8;")
            if width:
                lbl.setFixedWidth(width)
                hdr_row.addWidget(lbl)
            else:
                hdr_row.addWidget(lbl, 1)
        root.addLayout(hdr_row)

        # Scrollable column list
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 6, 0)
        self.list_layout.setSpacing(8)
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, 1)

        # Footer
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("background-color: #F1F5F9; max-height: 1px; border: none;")
        root.addWidget(divider)

        footer = QHBoxLayout()
        hint = QLabel("提示：内置列不可删除，但可取消勾选在表格中隐藏")
        hint.setStyleSheet("font-size: 12px; color: #94A3B8;")
        footer.addWidget(hint)
        footer.addStretch()

        close_btn = QPushButton("取消")
        close_btn.setMinimumWidth(84)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.reject)

        save_btn = QPushButton("保存更改")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setMinimumWidth(96)
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._on_save_all)

        footer.addWidget(close_btn)
        footer.addWidget(save_btn)
        root.addLayout(footer)

    def _clear_rows(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._row_widgets.clear()

    def _load_columns(self) -> None:
        self._clear_rows()
        columns = self.db.get_columns(visible_only=False)
        for idx, col in enumerate(columns):
            self._add_column_row(col, idx, len(columns))
        self.list_layout.addStretch()

    def _add_column_row(self, col: ColumnDef, idx: int, total: int) -> None:
        row_frame = QFrame()
        row_frame.setStyleSheet(
            """
            QFrame {
                background-color: #FFFFFF;
                border: 1px solid #EEF2F6;
                border-radius: 8px;
            }
            """
        )
        row_layout = QHBoxLayout(row_frame)
        row_layout.setContentsMargins(10, 8, 10, 8)
        row_layout.setSpacing(10)

        visible_cb = QCheckBox()
        visible_cb.setChecked(col.is_visible)
        visible_cb.setFixedWidth(36)
        visible_cb.setToolTip("是否在主表格中显示此列")

        name_edit = QLineEdit(col.name)

        type_combo = QComboBox()
        type_combo.setFixedWidth(160)
        for type_key, type_label in COLUMN_TYPES.items():
            type_combo.addItem(type_label, type_key)
        type_idx = type_combo.findData(col.col_type)
        if type_idx >= 0:
            type_combo.setCurrentIndex(type_idx)

        up_btn = QPushButton("↑")
        up_btn.setObjectName("IconMiniButton")
        up_btn.setFixedSize(30, 30)
        up_btn.setEnabled(idx > 0)
        up_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        up_btn.clicked.connect(lambda _=False, cid=col.id: self._move_column(cid, -1))

        down_btn = QPushButton("↓")
        down_btn.setObjectName("IconMiniButton")
        down_btn.setFixedSize(30, 30)
        down_btn.setEnabled(idx < total - 1)
        down_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        down_btn.clicked.connect(lambda _=False, cid=col.id: self._move_column(cid, 1))

        del_btn = QPushButton("删除")
        del_btn.setObjectName("DangerButton" if not col.is_builtin else "IconMiniButton")
        del_btn.setFixedSize(56, 30)
        if col.is_builtin:
            del_btn.setEnabled(False)
            del_btn.setText("内置")
            del_btn.setToolTip("内置默认列不可删除，可通过左侧复选框隐藏")
        else:
            del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            del_btn.clicked.connect(lambda _=False, cid=col.id, cname=col.name: self._on_delete_column(cid, cname))

        row_layout.addWidget(visible_cb)
        row_layout.addWidget(name_edit, 1)
        row_layout.addWidget(type_combo)
        row_layout.addWidget(up_btn)
        row_layout.addWidget(down_btn)
        row_layout.addWidget(del_btn)

        self.list_layout.addWidget(row_frame)
        self._row_widgets.append(
            {
                "id": col.id,
                "visible_cb": visible_cb,
                "name_edit": name_edit,
                "type_combo": type_combo,
            }
        )

    def _persist_current_edits(self) -> bool:
        for item in self._row_widgets:
            name = item["name_edit"].text().strip()
            if not name:
                QMessageBox.warning(self, "提示", "列名称不能为空。")
                item["name_edit"].setFocus()
                return False
            self.db.update_column(
                col_id=item["id"],
                name=name,
                col_type=item["type_combo"].currentData(),
                is_visible=item["visible_cb"].isChecked(),
            )
        return True

    def _on_add_column(self) -> None:
        name = self.new_name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入新列名称。")
            self.new_name_input.setFocus()
            return
        if not self._persist_current_edits():
            return
        col_type = self.new_type_combo.currentData()
        self.db.add_column(name=name, col_type=col_type, is_visible=True)
        self.new_name_input.clear()
        self.changed = True
        self._load_columns()

    def _move_column(self, col_id: int, delta: int) -> None:
        if not self._persist_current_edits():
            return
        ids = [item["id"] for item in self._row_widgets]
        idx = ids.index(col_id)
        target = idx + delta
        if 0 <= target < len(ids):
            ids[idx], ids[target] = ids[target], ids[idx]
            self.db.reorder_columns(ids)
            self.changed = True
            self._load_columns()

    def _on_delete_column(self, col_id: int, col_name: str) -> None:
        reply = QMessageBox.question(
            self,
            "确认删除列",
            f"确定要删除自定义列「{col_name}」吗？\n删除后，已有记录中该列的数据也会一并移除。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        if not self._persist_current_edits():
            return
        self.db.delete_column(col_id)
        self.changed = True
        self._load_columns()

    def _on_save_all(self) -> None:
        if not self._persist_current_edits():
            return
        self.changed = True
        self.accept()
