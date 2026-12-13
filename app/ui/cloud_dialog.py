from datetime import datetime
from typing import Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.cloud_sync import CloudConfig, CloudConfigStore, CloudSyncClient, CloudSyncError
from app.crypto import CryptoError
from app.database import Database


class CloudBackupDialog(QDialog):
    """Minimalist white dialog for Cloudflare D1 end-to-end encrypted cloud backup & restore."""

    def __init__(self, db: Database, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db = db
        self.config_store = CloudConfigStore(db.db_path.parent)
        self.data_restored = False
        self._backups: List[Dict] = []

        self.setWindowTitle("云端加密备份 (Cloudflare D1)")
        self.setMinimumSize(700, 620)
        self.resize(740, 660)
        self.setModal(True)

        self._build_ui()
        self._load_config()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(14)

        # Header
        header = QVBoxLayout()
        header.setSpacing(4)
        title = QLabel("云端加密备份 · Cloudflare D1")
        title.setStyleSheet("font-size: 17px; font-weight: 700; color: #0F172A;")
        desc = QLabel("数据在本地使用 PBKDF2-HMAC-SHA256 + AES-256-GCM 加密后上传，云端仅保存密文")
        desc.setStyleSheet("font-size: 12px; color: #94A3B8;")
        header.addWidget(title)
        header.addWidget(desc)
        root.addLayout(header)

        # Connection settings card
        conn_card = QFrame()
        conn_card.setStyleSheet(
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
        conn_layout = QGridLayout(conn_card)
        conn_layout.setContentsMargins(16, 14, 16, 14)
        conn_layout.setHorizontalSpacing(12)
        conn_layout.setVerticalSpacing(10)

        lbl_style = "font-size: 12px; font-weight: 600; color: #475569;"

        url_lbl = QLabel("Worker 地址")
        url_lbl.setStyleSheet(lbl_style)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://account-magic-box-sync.yourname.workers.dev")

        token_lbl = QLabel("API 访问令牌")
        token_lbl.setStyleSheet(lbl_style)
        token_row = QHBoxLayout()
        token_row.setSpacing(6)
        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("部署时设置的 API_SECRET")
        self.token_input.setEchoMode(QLineEdit.EchoMode.Password)
        token_eye = QPushButton("显示")
        token_eye.setObjectName("IconMiniButton")
        token_eye.setFixedHeight(34)
        token_eye.setCursor(Qt.CursorShape.PointingHandCursor)
        token_eye.clicked.connect(lambda: self._toggle_echo(self.token_input, token_eye))
        token_row.addWidget(self.token_input, 1)
        token_row.addWidget(token_eye)

        vault_lbl = QLabel("空间 ID")
        vault_lbl.setStyleSheet(lbl_style)
        self.vault_input = QLineEdit()
        self.vault_input.setPlaceholderText("default")

        dev_lbl = QLabel("设备名称")
        dev_lbl.setStyleSheet(lbl_style)
        self.device_input = QLineEdit()
        self.device_input.setPlaceholderText("例如：Work-PC")

        conn_layout.addWidget(url_lbl, 0, 0)
        conn_layout.addWidget(self.url_input, 0, 1, 1, 3)
        conn_layout.addWidget(token_lbl, 1, 0)
        conn_layout.addLayout(token_row, 1, 1, 1, 3)
        conn_layout.addWidget(vault_lbl, 2, 0)
        conn_layout.addWidget(self.vault_input, 2, 1)
        conn_layout.addWidget(dev_lbl, 2, 2)
        conn_layout.addWidget(self.device_input, 2, 3)

        conn_btn_row = QHBoxLayout()
        conn_btn_row.setSpacing(8)
        self.status_lbl = QLabel("未连接")
        self.status_lbl.setStyleSheet("font-size: 12px; color: #64748B;")

        save_cfg_btn = QPushButton("保存配置")
        save_cfg_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_cfg_btn.clicked.connect(self._on_save_config)

        test_btn = QPushButton("测试连接")
        test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        test_btn.clicked.connect(self._on_test_connection)

        conn_btn_row.addWidget(self.status_lbl, 1)
        conn_btn_row.addWidget(save_cfg_btn)
        conn_btn_row.addWidget(test_btn)
        conn_layout.addLayout(conn_btn_row, 3, 0, 1, 4)

        root.addWidget(conn_card)

        # E2EE Passphrase & Actions Card
        crypto_card = QFrame()
        crypto_card.setStyleSheet(
            """
            QFrame {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 10px;
            }
            QLabel {
                background: transparent;
                border: none;
            }
            """
        )
        crypto_layout = QVBoxLayout(crypto_card)
        crypto_layout.setContentsMargins(16, 14, 16, 14)
        crypto_layout.setSpacing(10)

        pass_hdr = QHBoxLayout()
        pass_lbl = QLabel("端到端加密口令")
        pass_lbl.setStyleSheet(lbl_style)
        pass_note = QLabel("仅在本地用于加解密，不会写入硬盘或上传至云端")
        pass_note.setStyleSheet("font-size: 11px; color: #94A3B8;")
        pass_hdr.addWidget(pass_lbl)
        pass_hdr.addStretch()
        pass_hdr.addWidget(pass_note)
        crypto_layout.addLayout(pass_hdr)

        pass_row = QHBoxLayout()
        pass_row.setSpacing(8)
        self.passphrase_input = QLineEdit()
        self.passphrase_input.setPlaceholderText("输入加密/解密口令（至少 6 位，请牢记此口令）")
        self.passphrase_input.setEchoMode(QLineEdit.EchoMode.Password)

        pass_eye = QPushButton("显示")
        pass_eye.setObjectName("IconMiniButton")
        pass_eye.setFixedHeight(34)
        pass_eye.setCursor(Qt.CursorShape.PointingHandCursor)
        pass_eye.clicked.connect(lambda: self._toggle_echo(self.passphrase_input, pass_eye))

        pass_row.addWidget(self.passphrase_input, 1)
        pass_row.addWidget(pass_eye)
        crypto_layout.addLayout(pass_row)

        act_row = QHBoxLayout()
        act_row.setSpacing(10)

        self.upload_btn = QPushButton("⬆  加密并上传备份")
        self.upload_btn.setObjectName("PrimaryButton")
        self.upload_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.upload_btn.clicked.connect(self._on_upload)

        self.download_latest_btn = QPushButton("⬇  解密恢复最新备份")
        self.download_latest_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.download_latest_btn.clicked.connect(lambda: self._on_restore(None))

        self.refresh_btn = QPushButton("刷新历史列表")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self._on_refresh_list)

        act_row.addWidget(self.upload_btn)
        act_row.addWidget(self.download_latest_btn)
        act_row.addStretch()
        act_row.addWidget(self.refresh_btn)
        crypto_layout.addLayout(act_row)

        root.addWidget(crypto_card)

        # Cloud history table
        hist_lbl = QLabel("云端历史快照（最多自动保留最近 30 个版本）")
        hist_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569;")
        root.addWidget(hist_lbl)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["备份时间", "来源设备", "记录数", "密文大小", "操作"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 136)
        self.table.setStyleSheet(
            "QTableWidget { border: 1px solid #EEF2F6; border-radius: 8px; }"
        )
        root.addWidget(self.table, 1)

        # Footer
        footer = QHBoxLayout()
        footer.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.setMinimumWidth(88)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        root.addLayout(footer)

    def _toggle_echo(self, edit: QLineEdit, btn: QPushButton) -> None:
        if edit.echoMode() == QLineEdit.EchoMode.Password:
            edit.setEchoMode(QLineEdit.EchoMode.Normal)
            btn.setText("隐藏")
        else:
            edit.setEchoMode(QLineEdit.EchoMode.Password)
            btn.setText("显示")

    def _load_config(self) -> None:
        cfg = self.config_store.load()
        self.url_input.setText(cfg.worker_url)
        self.token_input.setText(cfg.api_token)
        self.vault_input.setText(cfg.vault_id)
        self.device_input.setText(cfg.device_name)

    def _current_config(self) -> CloudConfig:
        return CloudConfig(
            worker_url=self.url_input.text().strip(),
            api_token=self.token_input.text().strip(),
            vault_id=self.vault_input.text().strip() or "default",
            device_name=self.device_input.text().strip(),
        )

    def _set_busy(self, busy: bool, status_text: str = "") -> None:
        self.upload_btn.setEnabled(not busy)
        self.download_latest_btn.setEnabled(not busy)
        self.refresh_btn.setEnabled(not busy)
        if status_text:
            self.status_lbl.setText(status_text)
        QApplication.processEvents()

    def _on_save_config(self) -> None:
        cfg = self._current_config()
        self.config_store.save(cfg)
        self.status_lbl.setText("连接配置已保存到本地")

    def _on_test_connection(self) -> None:
        cfg = self._current_config()
        self.config_store.save(cfg)
        self._set_busy(True, "正在测试连接...")
        try:
            client = CloudSyncClient(cfg)
            _, msg = client.test_connection()
            self.status_lbl.setText(msg)
            self._populate_backups(client.list_backups())
        except CloudSyncError as exc:
            self.status_lbl.setText("连接失败")
            QMessageBox.warning(self, "连接失败", str(exc))
        finally:
            self._set_busy(False)

    def _on_refresh_list(self) -> None:
        cfg = self._current_config()
        self.config_store.save(cfg)
        self._set_busy(True, "正在获取云端历史快照...")
        try:
            client = CloudSyncClient(cfg)
            backups = client.list_backups()
            self._populate_backups(backups)
            self.status_lbl.setText(f"已刷新，共 {len(backups)} 个快照")
        except CloudSyncError as exc:
            self.status_lbl.setText("获取列表失败")
            QMessageBox.warning(self, "获取失败", str(exc))
        finally:
            self._set_busy(False)

    def _on_upload(self) -> None:
        passphrase = self.passphrase_input.text()
        if len(passphrase) < 6:
            QMessageBox.warning(self, "提示", "请输入至少 6 位的端到端加密口令。")
            self.passphrase_input.setFocus()
            return

        cfg = self._current_config()
        self.config_store.save(cfg)
        self._set_busy(True, "正在本地加密并上传至 Cloudflare D1...")
        try:
            client = CloudSyncClient(cfg)
            res = client.upload_backup(self.db, passphrase)
            self.status_lbl.setText(f"上传成功！已加密备份 {res.get('record_count', 0)} 条记录")
            self._populate_backups(client.list_backups())
            QMessageBox.information(
                self,
                "备份成功",
                f"已完成本地 AES-256-GCM 加密并上传至 Cloudflare D1。\n"
                f"备份记录数：{res.get('record_count', 0)} 条\n"
                f"快照 ID：{res.get('id', '')[:8]}...",
            )
        except (CryptoError, CloudSyncError) as exc:
            self.status_lbl.setText("上传失败")
            QMessageBox.warning(self, "上传失败", str(exc))
        finally:
            self._set_busy(False)

    def _on_restore(self, backup_id: Optional[str]) -> None:
        passphrase = self.passphrase_input.text()
        if not passphrase:
            QMessageBox.warning(self, "提示", "请先输入解密口令。")
            self.passphrase_input.setFocus()
            return

        box = QMessageBox(self)
        box.setWindowTitle("选择恢复方式")
        box.setText("解密云端备份后，你希望如何写入本地数据库？")
        box.setInformativeText(
            "· 合并导入：保留本地现有数据，追加云端记录与自定义列\n"
            "· 覆盖恢复：清空本地所有数据，完全还原为该云端快照"
        )
        merge_btn = box.addButton("合并导入", QMessageBox.ButtonRole.AcceptRole)
        replace_btn = box.addButton("覆盖恢复", QMessageBox.ButtonRole.DestructiveRole)
        cancel_btn = box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()

        clicked = box.clickedButton()
        if clicked == cancel_btn or clicked is None:
            return
        replace_existing = clicked == replace_btn

        cfg = self._current_config()
        self.config_store.save(cfg)
        self._set_busy(True, "正在下载并解密云端备份...")
        try:
            client = CloudSyncClient(cfg)
            count, _ = client.download_and_restore(
                self.db,
                passphrase=passphrase,
                backup_id=backup_id,
                replace_existing=replace_existing,
            )
            self.data_restored = True
            mode_text = "覆盖恢复" if replace_existing else "合并导入"
            self.status_lbl.setText(f"{mode_text}成功，共恢复 {count} 条记录")
            QMessageBox.information(self, "恢复成功", f"解密校验通过，已{mode_text} {count} 条账号记录。")
        except (CryptoError, CloudSyncError) as exc:
            self.status_lbl.setText("解密或恢复失败")
            QMessageBox.warning(self, "恢复失败", str(exc))
        finally:
            self._set_busy(False)

    def _on_delete_snapshot(self, backup_id: str) -> None:
        reply = QMessageBox.question(
            self,
            "确认删除云端快照",
            "确定要从 Cloudflare D1 永久删除该历史备份吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        cfg = self._current_config()
        self._set_busy(True, "正在删除云端快照...")
        try:
            client = CloudSyncClient(cfg)
            client.delete_backup(backup_id)
            backups = client.list_backups()
            self._populate_backups(backups)
            self.status_lbl.setText("已删除云端快照")
        except CloudSyncError as exc:
            self.status_lbl.setText("删除失败")
            QMessageBox.warning(self, "删除失败", str(exc))
        finally:
            self._set_busy(False)

    def _format_time(self, iso_str: str) -> str:
        try:
            dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone()
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            return iso_str

    def _format_size(self, size_bytes: int) -> str:
        if size_bytes < 1024:
            return f"{size_bytes} B"
        return f"{size_bytes / 1024:.1f} KB"

    def _populate_backups(self, backups: List[Dict]) -> None:
        self._backups = backups
        self.table.setRowCount(len(backups))
        for row_idx, item in enumerate(backups):
            bid = item.get("id", "")
            self.table.setItem(row_idx, 0, QTableWidgetItem(self._format_time(item.get("created_at", ""))))
            self.table.setItem(row_idx, 1, QTableWidgetItem(item.get("device_name") or "-"))
            self.table.setItem(row_idx, 2, QTableWidgetItem(f"{item.get('record_count', 0)} 条"))
            self.table.setItem(row_idx, 3, QTableWidgetItem(self._format_size(int(item.get("payload_size", 0)))))

            act_widget = QWidget()
            act_widget.setStyleSheet("background: transparent;")
            act_layout = QHBoxLayout(act_widget)
            act_layout.setContentsMargins(4, 4, 4, 4)
            act_layout.setSpacing(6)
            act_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

            restore_btn = QPushButton("恢复")
            restore_btn.setObjectName("IconMiniButton")
            restore_btn.setFixedHeight(26)
            restore_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            restore_btn.clicked.connect(lambda _=False, b=bid: self._on_restore(b))

            del_btn = QPushButton("删除")
            del_btn.setObjectName("DangerButton")
            del_btn.setFixedHeight(26)
            del_btn.setStyleSheet("padding: 2px 8px; font-size: 12px; border-radius: 6px;")
            del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            del_btn.clicked.connect(lambda _=False, b=bid: self._on_delete_snapshot(b))

            act_layout.addWidget(restore_btn)
            act_layout.addWidget(del_btn)
            self.table.setCellWidget(row_idx, 4, act_widget)
