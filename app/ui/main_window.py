import webbrowser
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QColor, QGuiApplication, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.database import AccountRecord, ColumnDef, Database
from app.ui.account_dialog import AccountDialog
from app.ui.cloud_dialog import CloudBackupDialog
from app.ui.column_dialog import ColumnManagerDialog
from app.ui.toast import Toast


class MainWindow(QMainWindow):
    def __init__(self, db: Database, icon_path: Optional[Path] = None) -> None:
        super().__init__()
        self.db = db
        self.icon_path = icon_path
        self.current_category = "全部"
        self.reveal_secrets = False
        self._visible_columns: List[ColumnDef] = []
        self._records: List[AccountRecord] = []

        self.setWindowTitle("账号魔盒")
        self.resize(1160, 720)
        self.setMinimumSize(880, 560)

        self._build_ui()
        self._bind_shortcuts()
        self.toast = Toast(self)
        self.refresh_all()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ── Left Sidebar ──────────────────────────────────────────────
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(216)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(14, 22, 14, 16)
        side_layout.setSpacing(10)

        # Brand
        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(6, 0, 6, 8)
        brand_row.setSpacing(10)

        if self.icon_path and self.icon_path.exists():
            icon_lbl = QLabel()
            pix = QPixmap(str(self.icon_path)).scaled(
                36,
                36,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            icon_lbl.setPixmap(pix)
            icon_lbl.setFixedSize(36, 36)
            icon_lbl.setStyleSheet("border: 1px solid #EEF2F6; border-radius: 8px; background: #FFFFFF;")
            brand_row.addWidget(icon_lbl)

        brand_box = QVBoxLayout()
        brand_box.setContentsMargins(0, 0, 0, 0)
        brand_box.setSpacing(2)
        app_title = QLabel("账号魔盒")
        app_title.setObjectName("AppTitle")
        app_sub = QLabel("Account Magic Box")
        app_sub.setObjectName("AppSubtitle")
        brand_box.addWidget(app_title)
        brand_box.addWidget(app_sub)
        brand_row.addLayout(brand_box)
        brand_row.addStretch()
        side_layout.addLayout(brand_row)

        cat_hdr = QLabel("分类目录")
        cat_hdr.setObjectName("SidebarSectionLabel")
        side_layout.addWidget(cat_hdr)

        self.category_list = QListWidget()
        self.category_list.setObjectName("CategoryList")
        self.category_list.setCursor(Qt.CursorShape.PointingHandCursor)
        self.category_list.currentItemChanged.connect(self._on_category_changed)
        side_layout.addWidget(self.category_list, 1)

        # Sidebar bottom actions
        side_div = QFrame()
        side_div.setFrameShape(QFrame.Shape.HLine)
        side_div.setStyleSheet("background-color: #EEF2F6; max-height: 1px; border: none;")
        side_layout.addWidget(side_div)

        self.cloud_btn = QPushButton("☁  云端加密备份")
        self.cloud_btn.setObjectName("GhostButton")
        self.cloud_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cloud_btn.clicked.connect(self._open_cloud_backup)
        side_layout.addWidget(self.cloud_btn)

        self.col_manage_btn = QPushButton("⚙  自定义列管理")
        self.col_manage_btn.setObjectName("GhostButton")
        self.col_manage_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.col_manage_btn.clicked.connect(self._open_column_manager)
        side_layout.addWidget(self.col_manage_btn)

        self.io_btn = QPushButton("⇅  导入 / 导出")
        self.io_btn.setObjectName("GhostButton")
        self.io_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.io_btn.clicked.connect(self._show_io_menu)
        side_layout.addWidget(self.io_btn)

        main_layout.addWidget(sidebar)

        # ── Right Content Area ────────────────────────────────────────
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # Top Toolbar
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(24, 16, 24, 16)
        top_layout.setSpacing(12)

        self.page_title = QLabel("全部账号")
        self.page_title.setObjectName("PageTitle")
        self.count_badge = QLabel("0")
        self.count_badge.setObjectName("RecordCountBadge")

        top_layout.addWidget(self.page_title)
        top_layout.addWidget(self.count_badge)
        top_layout.addSpacing(12)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText("搜索平台、账号、域名、Token 或任意自定义列... (Ctrl+F)")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.refresh_table)
        top_layout.addWidget(self.search_input, 1)

        self.reveal_btn = QPushButton("显示敏感信息")
        self.reveal_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reveal_btn.clicked.connect(self._toggle_reveal_secrets)
        top_layout.addWidget(self.reveal_btn)

        self.add_btn = QPushButton("+ 新建账号")
        self.add_btn.setObjectName("PrimaryButton")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._on_add_account)
        top_layout.addWidget(self.add_btn)

        right_layout.addWidget(top_bar)

        # Center Stack (Table vs Empty State)
        self.stack = QStackedWidget()

        # Page 0: Table
        table_wrap = QWidget()
        table_layout = QVBoxLayout(table_wrap)
        table_layout.setContentsMargins(20, 8, 20, 8)
        table_layout.setSpacing(0)

        self.table = QTableWidget()
        self.table.setAlternatingRowColors(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(46)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_table_context_menu)
        self.table.cellDoubleClicked.connect(self._on_cell_double_clicked)

        table_layout.addWidget(self.table)
        self.stack.addWidget(table_wrap)

        # Page 1: Empty State
        empty_wrap = QWidget()
        empty_layout = QVBoxLayout(empty_wrap)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.setSpacing(10)

        self.empty_title = QLabel("还没有记录任何账号")
        self.empty_title.setObjectName("EmptyStateTitle")
        self.empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.empty_desc = QLabel("点击下方按钮添加你的第一条账号、密码、域名或 Token")
        self.empty_desc.setObjectName("EmptyStateDesc")
        self.empty_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)

        empty_btn = QPushButton("+ 新建账号")
        empty_btn.setObjectName("PrimaryButton")
        empty_btn.setFixedWidth(130)
        empty_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        empty_btn.clicked.connect(self._on_add_account)

        empty_layout.addWidget(self.empty_title)
        empty_layout.addWidget(self.empty_desc)
        empty_layout.addSpacing(6)
        empty_layout.addWidget(empty_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self.stack.addWidget(empty_wrap)

        right_layout.addWidget(self.stack, 1)

        # Bottom Status Bar
        bottom_bar = QFrame()
        bottom_bar.setObjectName("BottomBar")
        bottom_layout = QHBoxLayout(bottom_bar)
        bottom_layout.setContentsMargins(24, 9, 24, 9)

        hint_lbl = QLabel("双击行编辑 · 右键单元格快捷复制（敏感字段自动复制原文）")
        hint_lbl.setObjectName("StatusHint")
        self.db_status_lbl = QLabel(f"本地存储：{self.db.db_path.name}")
        self.db_status_lbl.setObjectName("StatusHint")

        bottom_layout.addWidget(hint_lbl)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.db_status_lbl)

        right_layout.addWidget(bottom_bar)
        main_layout.addWidget(right_panel, 1)

    def _bind_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self._on_add_account)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self.search_input.setFocus)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast.reposition()

    # ── Data Refresh ──────────────────────────────────────────────────

    def refresh_all(self) -> None:
        self.refresh_categories()
        self.refresh_table()

    def refresh_categories(self) -> None:
        counts = self.db.get_category_counts()
        total = sum(counts.values())
        categories = self.db.get_all_categories()

        self.category_list.blockSignals(True)
        self.category_list.clear()

        all_item = QListWidgetItem(f"全部账号   ({total})")
        all_item.setData(Qt.ItemDataRole.UserRole, "全部")
        self.category_list.addItem(all_item)

        selected_row = 0
        for idx, cat in enumerate(categories, start=1):
            cnt = counts.get(cat, 0)
            label = f"{cat}   ({cnt})" if cnt > 0 else cat
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, cat)
            self.category_list.addItem(item)
            if cat == self.current_category:
                selected_row = idx

        self.category_list.setCurrentRow(selected_row)
        self.category_list.blockSignals(False)

    def refresh_table(self) -> None:
        self._visible_columns = self.db.get_columns(visible_only=True)
        keyword = self.search_input.text().strip()
        self._records = self.db.get_accounts(category=self.current_category, search=keyword)

        self.page_title.setText("全部账号" if self.current_category == "全部" else self.current_category)
        self.count_badge.setText(str(len(self._records)))

        if not self._records:
            if keyword:
                self.empty_title.setText("未找到匹配的账号记录")
                self.empty_desc.setText("尝试更换搜索关键词，或新建一条记录")
            else:
                self.empty_title.setText("还没有记录任何账号")
                self.empty_desc.setText("点击下方按钮添加你的第一条账号、密码、域名或 Token")
            self.stack.setCurrentIndex(1)
            return

        self.stack.setCurrentIndex(0)

        show_category_col = self.current_category == "全部"
        headers: List[str] = []
        if show_category_col:
            headers.append("分类")
        headers.extend([c.name for c in self._visible_columns])
        headers.append("操作")

        self.table.clearContents()
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(self._records))

        header_view = self.table.horizontalHeader()
        for col_idx in range(len(headers)):
            if col_idx == len(headers) - 1:
                header_view.setSectionResizeMode(col_idx, QHeaderView.ResizeMode.Fixed)
                self.table.setColumnWidth(col_idx, 126)
            elif show_category_col and col_idx == 0:
                header_view.setSectionResizeMode(col_idx, QHeaderView.ResizeMode.ResizeToContents)
            else:
                header_view.setSectionResizeMode(col_idx, QHeaderView.ResizeMode.Stretch)

        col_offset = 1 if show_category_col else 0

        for row_idx, rec in enumerate(self._records):
            if show_category_col:
                cat_item = QTableWidgetItem(rec.category)
                cat_item.setForeground(QColor("#64748B"))
                cat_item.setData(Qt.ItemDataRole.UserRole, rec.category)
                self.table.setItem(row_idx, 0, cat_item)

            for i, col in enumerate(self._visible_columns):
                raw_val = rec.data.get(col.key, "")
                if col.col_type == "secret" and raw_val and not self.reveal_secrets:
                    display_val = "••••••••••••"
                else:
                    display_val = raw_val.replace("\n", " ")

                item = QTableWidgetItem(display_val)
                item.setData(Qt.ItemDataRole.UserRole, raw_val)
                item.setData(Qt.ItemDataRole.UserRole + 1, col.col_type)
                item.setData(Qt.ItemDataRole.UserRole + 2, col.name)

                if col.col_type == "url" and raw_val:
                    item.setForeground(QColor("#2563EB"))
                elif col.col_type == "secret" and raw_val and not self.reveal_secrets:
                    item.setForeground(QColor("#94A3B8"))

                if raw_val and (col.col_type != "secret" or self.reveal_secrets):
                    item.setToolTip(raw_val)
                elif col.col_type == "secret" and raw_val:
                    item.setToolTip("敏感信息已隐藏，右键可复制原文")

                self.table.setItem(row_idx, col_offset + i, item)

            # Action cell
            action_cell = QWidget()
            action_cell.setStyleSheet("background: transparent;")
            act_layout = QHBoxLayout(action_cell)
            act_layout.setContentsMargins(4, 4, 4, 4)
            act_layout.setSpacing(6)
            act_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

            edit_btn = QPushButton("编辑")
            edit_btn.setObjectName("IconMiniButton")
            edit_btn.setFixedHeight(28)
            edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            edit_btn.clicked.connect(lambda _=False, rid=rec.id: self._on_edit_account(rid))

            del_btn = QPushButton("删除")
            del_btn.setObjectName("DangerButton")
            del_btn.setFixedHeight(28)
            del_btn.setStyleSheet("padding: 3px 9px; font-size: 12px; border-radius: 6px;")
            del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            del_btn.clicked.connect(lambda _=False, rid=rec.id: self._on_delete_account(rid))

            act_layout.addWidget(edit_btn)
            act_layout.addWidget(del_btn)
            self.table.setCellWidget(row_idx, len(headers) - 1, action_cell)

    # ── Event Handlers ────────────────────────────────────────────────

    def _on_category_changed(self, current: Optional[QListWidgetItem], _prev) -> None:
        if current is None:
            return
        self.current_category = current.data(Qt.ItemDataRole.UserRole) or "全部"
        self.refresh_table()

    def _toggle_reveal_secrets(self) -> None:
        self.reveal_secrets = not self.reveal_secrets
        if self.reveal_secrets:
            self.reveal_btn.setText("隐藏敏感信息")
            self.reveal_btn.setObjectName("ToggleActiveButton")
        else:
            self.reveal_btn.setText("显示敏感信息")
            self.reveal_btn.setObjectName("")
        self.reveal_btn.style().unpolish(self.reveal_btn)
        self.reveal_btn.style().polish(self.reveal_btn)
        self.refresh_table()

    def _on_add_account(self) -> None:
        dlg = AccountDialog(
            columns=self.db.get_columns(visible_only=False),
            categories=self.db.get_all_categories(),
            default_category=self.current_category,
            parent=self,
        )
        if dlg.exec() == AccountDialog.DialogCode.Accepted:
            category, data = dlg.get_result()
            self.db.add_account(category, data)
            self.refresh_all()
            self.toast.show_message("已保存新账号记录")

    def _on_edit_account(self, record_id: int) -> None:
        rec = self.db.get_account(record_id)
        if not rec:
            return
        dlg = AccountDialog(
            columns=self.db.get_columns(visible_only=False),
            categories=self.db.get_all_categories(),
            record=rec,
            parent=self,
        )
        if dlg.exec() == AccountDialog.DialogCode.Accepted:
            category, data = dlg.get_result()
            self.db.update_account(record_id, category, data)
            self.refresh_all()
            self.toast.show_message("已更新账号记录")

    def _on_delete_account(self, record_id: int) -> None:
        rec = self.db.get_account(record_id)
        if not rec:
            return
        label = rec.data.get("service") or rec.data.get("account") or f"记录 #{record_id}"
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除「{label}」吗？此操作无法撤销。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_account(record_id)
            self.refresh_all()
            self.toast.show_message("已删除记录")

    def _on_cell_double_clicked(self, row: int, _col: int) -> None:
        if 0 <= row < len(self._records):
            self._on_edit_account(self._records[row].id)

    def _show_table_context_menu(self, pos: QPoint) -> None:
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        row = index.row()
        col = index.column()
        if not (0 <= row < len(self._records)):
            return

        rec = self._records[row]
        menu = QMenu(self)

        # Current cell copy
        item = self.table.item(row, col)
        if item is not None:
            raw_val = item.data(Qt.ItemDataRole.UserRole) or ""
            col_type = item.data(Qt.ItemDataRole.UserRole + 1) or ""
            col_name = item.data(Qt.ItemDataRole.UserRole + 2) or "单元格"
            if raw_val:
                copy_cell_act = QAction(f"复制「{col_name}」", self)
                copy_cell_act.triggered.connect(lambda: self._copy_to_clipboard(raw_val, col_name))
                menu.addAction(copy_cell_act)
                if col_type == "url":
                    open_act = QAction("在浏览器中打开链接", self)
                    open_act.triggered.connect(lambda: self._open_url(raw_val))
                    menu.addAction(open_act)
                menu.addSeparator()

        # Quick copy submenu for all non-empty fields
        all_cols = self.db.get_columns(visible_only=False)
        quick_copy_menu = menu.addMenu("快捷复制字段")
        has_any = False
        for c in all_cols:
            val = rec.data.get(c.key, "")
            if val:
                has_any = True
                act = QAction(f"复制 {c.name}", self)
                act.triggered.connect(lambda _=False, v=val, n=c.name: self._copy_to_clipboard(v, n))
                quick_copy_menu.addAction(act)
        if not has_any:
            quick_copy_menu.setEnabled(False)

        menu.addSeparator()

        edit_act = QAction("编辑账号", self)
        edit_act.triggered.connect(lambda: self._on_edit_account(rec.id))
        menu.addAction(edit_act)

        del_act = QAction("删除账号", self)
        del_act.triggered.connect(lambda: self._on_delete_account(rec.id))
        menu.addAction(del_act)

        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _copy_to_clipboard(self, text: str, label: str) -> None:
        QGuiApplication.clipboard().setText(text)
        self.toast.show_message(f"已复制「{label}」到剪贴板")

    def _open_url(self, url: str) -> None:
        url = url.strip()
        if not url:
            return
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        webbrowser.open(url)

    def _open_cloud_backup(self) -> None:
        dlg = CloudBackupDialog(self.db, self)
        dlg.exec()
        if dlg.data_restored:
            self.refresh_all()
            self.toast.show_message("已从云端恢复并刷新数据")

    def _open_column_manager(self) -> None:
        dlg = ColumnManagerDialog(self.db, self)
        dlg.exec()
        if dlg.changed:
            self.refresh_table()
            self.toast.show_message("列配置已更新")

    def _show_io_menu(self) -> None:
        menu = QMenu(self)

        exp_json = QAction("导出为 JSON（含自定义列结构）", self)
        exp_json.triggered.connect(self._export_json)
        menu.addAction(exp_json)

        exp_csv = QAction("导出为 CSV 表格", self)
        exp_csv.triggered.connect(self._export_csv)
        menu.addAction(exp_csv)

        menu.addSeparator()

        imp_json = QAction("从 JSON 导入", self)
        imp_json.triggered.connect(self._import_json)
        menu.addAction(imp_json)

        imp_csv = QAction("从 CSV 导入", self)
        imp_csv.triggered.connect(self._import_csv)
        menu.addAction(imp_csv)

        pos = self.io_btn.mapToGlobal(QPoint(0, -menu.sizeHint().height()))
        menu.exec(pos)

    def _export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "导出 JSON", "account_box_backup.json", "JSON 文件 (*.json)")
        if not path:
            return
        count = self.db.export_json(Path(path))
        self.toast.show_message(f"已导出 {count} 条记录到 JSON")

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "导出 CSV", "account_box_export.csv", "CSV 表格 (*.csv)")
        if not path:
            return
        count = self.db.export_csv(Path(path))
        self.toast.show_message(f"已导出 {count} 条记录到 CSV")

    def _import_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入 JSON", "", "JSON 文件 (*.json)")
        if not path:
            return
        try:
            count = self.db.import_json(Path(path))
            self.refresh_all()
            self.toast.show_message(f"成功导入 {count} 条记录")
        except Exception as exc:
            QMessageBox.critical(self, "导入失败", f"无法解析 JSON 文件：\n{exc}")

    def _import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入 CSV", "", "CSV 表格 (*.csv)")
        if not path:
            return
        try:
            count = self.db.import_csv(Path(path))
            self.refresh_all()
            self.toast.show_message(f"成功导入 {count} 条记录")
        except Exception as exc:
            QMessageBox.critical(self, "导入失败", f"无法解析 CSV 文件：\n{exc}")
