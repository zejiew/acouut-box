import csv
import json
import sqlite3
import sys
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional


COLUMN_TYPES = {
    "text": "普通文本",
    "secret": "敏感信息 (隐藏显示)",
    "url": "域名 / 链接",
    "multiline": "多行文本",
}

DEFAULT_CATEGORIES = ["常用", "开发工具", "云服务", "社交媒体", "其他"]

DEFAULT_COLUMNS = [
    ("service", "平台 / 名称", "text", 1, 0, 1),
    ("account", "账号 / 邮箱", "text", 1, 1, 1),
    ("password", "密码", "secret", 1, 2, 1),
    ("domain", "关联域名", "url", 1, 3, 1),
    ("token", "Token / Key", "secret", 1, 4, 1),
    ("notes", "备注", "multiline", 1, 5, 1),
]


@dataclass
class ColumnDef:
    id: int
    key: str
    name: str
    col_type: str
    is_visible: bool
    sort_order: int
    is_builtin: bool


@dataclass
class AccountRecord:
    id: int
    category: str
    data: Dict[str, str]
    created_at: str
    updated_at: str


class Database:
    def __init__(self, db_path: Optional[Path] = None) -> None:
        if db_path is None:
            if getattr(sys, "frozen", False):
                base_dir = Path(sys.executable).resolve().parent
            else:
                base_dir = Path(__file__).resolve().parent.parent
            data_dir = base_dir / "data"
            data_dir.mkdir(parents=True, exist_ok=True)
            db_path = data_dir / "account_box.db"
        else:
            db_path.parent.mkdir(parents=True, exist_ok=True)

        self.db_path = db_path
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS columns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    col_type TEXT NOT NULL DEFAULT 'text',
                    is_visible INTEGER NOT NULL DEFAULT 1,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    is_builtin INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL DEFAULT '常用',
                    data_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

            count = conn.execute("SELECT COUNT(*) FROM columns").fetchone()[0]
            if count == 0:
                conn.executemany(
                    """
                    INSERT INTO columns (key, name, col_type, is_visible, sort_order, is_builtin)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    DEFAULT_COLUMNS,
                )

    # ── Column Operations ──────────────────────────────────────────────

    def get_columns(self, visible_only: bool = False) -> List[ColumnDef]:
        query = "SELECT * FROM columns"
        if visible_only:
            query += " WHERE is_visible = 1"
        query += " ORDER BY sort_order ASC, id ASC"

        with self._connect() as conn:
            rows = conn.execute(query).fetchall()
        return [
            ColumnDef(
                id=row["id"],
                key=row["key"],
                name=row["name"],
                col_type=row["col_type"],
                is_visible=bool(row["is_visible"]),
                sort_order=row["sort_order"],
                is_builtin=bool(row["is_builtin"]),
            )
            for row in rows
        ]

    def add_column(self, name: str, col_type: str = "text", is_visible: bool = True) -> ColumnDef:
        name = name.strip()
        if not name:
            raise ValueError("列名称不能为空")
        if col_type not in COLUMN_TYPES:
            col_type = "text"

        key = f"custom_{uuid.uuid4().hex[:8]}"
        with self._connect() as conn:
            max_order = conn.execute("SELECT COALESCE(MAX(sort_order), -1) FROM columns").fetchone()[0]
            cur = conn.execute(
                """
                INSERT INTO columns (key, name, col_type, is_visible, sort_order, is_builtin)
                VALUES (?, ?, ?, ?, ?, 0)
                """,
                (key, name, col_type, 1 if is_visible else 0, max_order + 1),
            )
            col_id = cur.lastrowid

        return ColumnDef(
            id=col_id,
            key=key,
            name=name,
            col_type=col_type,
            is_visible=is_visible,
            sort_order=max_order + 1,
            is_builtin=False,
        )

    def update_column(
        self,
        col_id: int,
        name: Optional[str] = None,
        col_type: Optional[str] = None,
        is_visible: Optional[bool] = None,
    ) -> None:
        fields = []
        values: List[Any] = []
        if name is not None:
            name = name.strip()
            if not name:
                raise ValueError("列名称不能为空")
            fields.append("name = ?")
            values.append(name)
        if col_type is not None and col_type in COLUMN_TYPES:
            fields.append("col_type = ?")
            values.append(col_type)
        if is_visible is not None:
            fields.append("is_visible = ?")
            values.append(1 if is_visible else 0)

        if not fields:
            return

        values.append(col_id)
        with self._connect() as conn:
            conn.execute(f"UPDATE columns SET {', '.join(fields)} WHERE id = ?", values)

    def reorder_columns(self, ordered_ids: List[int]) -> None:
        with self._connect() as conn:
            for idx, col_id in enumerate(ordered_ids):
                conn.execute("UPDATE columns SET sort_order = ? WHERE id = ?", (idx, col_id))

    def delete_column(self, col_id: int) -> None:
        with self._connect() as conn:
            row = conn.execute("SELECT key, is_builtin FROM columns WHERE id = ?", (col_id,)).fetchone()
            if not row:
                return
            if row["is_builtin"]:
                raise ValueError("内置默认列不可删除，可通过取消勾选来隐藏显示")
            col_key = row["key"]
            conn.execute("DELETE FROM columns WHERE id = ?", (col_id,))

            # Clean up deleted key from account records
            accounts = conn.execute("SELECT id, data_json FROM accounts").fetchall()
            for acc in accounts:
                data = json.loads(acc["data_json"])
                if col_key in data:
                    del data[col_key]
                    conn.execute(
                        "UPDATE accounts SET data_json = ? WHERE id = ?",
                        (json.dumps(data, ensure_ascii=False), acc["id"]),
                    )

    # ── Account Operations ─────────────────────────────────────────────

    def get_accounts(self, category: Optional[str] = None, search: str = "") -> List[AccountRecord]:
        query = "SELECT * FROM accounts"
        params: List[Any] = []
        if category and category != "全部":
            query += " WHERE category = ?"
            params.append(category)
        query += " ORDER BY updated_at DESC, id DESC"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()

        records: List[AccountRecord] = []
        kw = search.strip().lower()
        for row in rows:
            try:
                data = json.loads(row["data_json"])
            except json.JSONDecodeError:
                data = {}
            rec = AccountRecord(
                id=row["id"],
                category=row["category"],
                data={str(k): str(v) for k, v in data.items()},
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
            if kw:
                haystack = " ".join([rec.category, *rec.data.values()]).lower()
                if kw not in haystack:
                    continue
            records.append(rec)
        return records

    def get_account(self, account_id: int) -> Optional[AccountRecord]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
        if not row:
            return None
        return AccountRecord(
            id=row["id"],
            category=row["category"],
            data=json.loads(row["data_json"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def add_account(self, category: str, data: Dict[str, str]) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        category = category.strip() or "常用"
        clean_data = {k: v.strip() for k, v in data.items() if v is not None}
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO accounts (category, data_json, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (category, json.dumps(clean_data, ensure_ascii=False), now, now),
            )
            return int(cur.lastrowid)

    def update_account(self, account_id: int, category: str, data: Dict[str, str]) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        category = category.strip() or "常用"
        clean_data = {k: v.strip() for k, v in data.items() if v is not None}
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE accounts
                SET category = ?, data_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (category, json.dumps(clean_data, ensure_ascii=False), now, account_id),
            )

    def delete_account(self, account_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))

    def get_category_counts(self) -> Dict[str, int]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT category, COUNT(*) as cnt FROM accounts GROUP BY category"
            ).fetchall()
        return {row["category"]: row["cnt"] for row in rows}

    def get_all_categories(self) -> List[str]:
        counts = self.get_category_counts()
        result = list(DEFAULT_CATEGORIES)
        for cat in counts:
            if cat not in result:
                result.append(cat)
        return result

    # ── Import / Export ────────────────────────────────────────────────

    def export_payload_dict(self) -> Dict[str, Any]:
        columns = self.get_columns()
        accounts = self.get_accounts()
        return {
            "version": 1,
            "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "columns": [
                {
                    "key": c.key,
                    "name": c.name,
                    "col_type": c.col_type,
                    "is_visible": c.is_visible,
                    "sort_order": c.sort_order,
                    "is_builtin": c.is_builtin,
                }
                for c in columns
            ],
            "accounts": [
                {
                    "category": a.category,
                    "data": a.data,
                    "created_at": a.created_at,
                    "updated_at": a.updated_at,
                }
                for a in accounts
            ],
        }

    def import_payload_dict(self, payload: Dict[str, Any], replace_existing: bool = False) -> int:
        if not isinstance(payload, dict) or "accounts" not in payload:
            raise ValueError("无效的备份数据格式")

        if replace_existing:
            with self._connect() as conn:
                conn.execute("DELETE FROM accounts")
                conn.execute("DELETE FROM columns")
                incoming_cols = payload.get("columns", [])
                if incoming_cols:
                    for idx, col in enumerate(incoming_cols):
                        conn.execute(
                            """
                            INSERT INTO columns (key, name, col_type, is_visible, sort_order, is_builtin)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (
                                col.get("key") or f"custom_{uuid.uuid4().hex[:8]}",
                                (col.get("name") or "未命名列").strip(),
                                col.get("col_type", "text") if col.get("col_type") in COLUMN_TYPES else "text",
                                1 if col.get("is_visible", True) else 0,
                                int(col.get("sort_order", idx)),
                                1 if col.get("is_builtin", False) else 0,
                            ),
                        )
                else:
                    conn.executemany(
                        """
                        INSERT INTO columns (key, name, col_type, is_visible, sort_order, is_builtin)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        DEFAULT_COLUMNS,
                    )

                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                imported = 0
                for acc in payload.get("accounts", []):
                    raw_data = acc.get("data", {})
                    clean_data = {str(k): str(v).strip() for k, v in raw_data.items() if v is not None}
                    conn.execute(
                        """
                        INSERT INTO accounts (category, data_json, created_at, updated_at)
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            (acc.get("category") or "常用").strip() or "常用",
                            json.dumps(clean_data, ensure_ascii=False),
                            acc.get("created_at") or now,
                            acc.get("updated_at") or now,
                        ),
                    )
                    imported += 1
            return imported

        existing_cols = {c.key: c for c in self.get_columns()}
        existing_by_name = {c.name: c for c in existing_cols.values()}

        key_map: Dict[str, str] = {}
        for col in payload.get("columns", []):
            key = col.get("key", "")
            name = col.get("name", "").strip()
            col_type = col.get("col_type", "text")
            if key in existing_cols:
                key_map[key] = key
            elif name and name in existing_by_name:
                key_map[key] = existing_by_name[name].key
            elif name:
                new_col = self.add_column(name=name, col_type=col_type, is_visible=bool(col.get("is_visible", True)))
                key_map[key] = new_col.key

        imported = 0
        for acc in payload.get("accounts", []):
            raw_data = acc.get("data", {})
            mapped_data = {}
            for k, v in raw_data.items():
                target_key = key_map.get(k, k)
                mapped_data[target_key] = str(v)
            self.add_account(acc.get("category", "常用"), mapped_data)
            imported += 1
        return imported

    def export_json(self, file_path: Path) -> int:
        payload = self.export_payload_dict()
        file_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return len(payload["accounts"])

    def import_json(self, file_path: Path) -> int:
        payload = json.loads(file_path.read_text(encoding="utf-8"))
        return self.import_payload_dict(payload, replace_existing=False)

    def export_csv(self, file_path: Path) -> int:
        columns = self.get_columns()
        accounts = self.get_accounts()
        headers = ["分类"] + [c.name for c in columns] + ["更新时间"]

        with file_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for acc in accounts:
                row = [acc.category] + [acc.data.get(c.key, "") for c in columns] + [acc.updated_at]
                writer.writerow(row)
        return len(accounts)

    def import_csv(self, file_path: Path) -> int:
        existing_cols = {c.name: c for c in self.get_columns()}
        imported = 0
        with file_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                return 0
            col_map: Dict[str, str] = {}
            for field in reader.fieldnames:
                clean = field.strip()
                if clean in ("分类", "更新时间", "创建时间", ""):
                    continue
                if clean in existing_cols:
                    col_map[field] = existing_cols[clean].key
                else:
                    new_col = self.add_column(name=clean, col_type="text", is_visible=True)
                    existing_cols[clean] = new_col
                    col_map[field] = new_col.key

            for row in reader:
                category = (row.get("分类") or "常用").strip()
                data = {key: (row.get(field) or "").strip() for field, key in col_map.items()}
                if any(data.values()):
                    self.add_account(category, data)
                    imported += 1
        return imported
