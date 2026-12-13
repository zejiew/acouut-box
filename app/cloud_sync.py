import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.crypto import decrypt_backup, encrypt_backup
from app.database import Database


class CloudSyncError(Exception):
    """Raised when a Cloudflare backup API request fails."""


@dataclass
class CloudConfig:
    worker_url: str = ""
    api_token: str = ""
    vault_id: str = "default"
    device_name: str = ""

    def __post_init__(self) -> None:
        if not self.device_name:
            try:
                self.device_name = socket.gethostname()
            except Exception:
                self.device_name = "My-PC"
        if not self.vault_id:
            self.vault_id = "default"


class CloudConfigStore:
    """Persists non-passphrase Cloudflare connection settings locally."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "cloud_config.json"

    def load(self) -> CloudConfig:
        if not self.path.exists():
            return CloudConfig()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return CloudConfig(
                worker_url=str(raw.get("worker_url", "")).strip(),
                api_token=str(raw.get("api_token", "")).strip(),
                vault_id=str(raw.get("vault_id", "default")).strip() or "default",
                device_name=str(raw.get("device_name", "")).strip(),
            )
        except Exception:
            return CloudConfig()

    def save(self, config: CloudConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(asdict(config), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


class CloudSyncClient:
    """HTTP client for the Account Magic Box Cloudflare Workers + D1 API."""

    def __init__(self, config: CloudConfig, timeout: int = 20) -> None:
        self.config = config
        self.timeout = timeout

    def _base_url(self) -> str:
        url = self.config.worker_url.strip().rstrip("/")
        if not url:
            raise CloudSyncError("请先填写 Cloudflare Worker 地址")
        if not url.startswith(("https://", "http://")):
            url = "https://" + url
        return url

    def _request(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
        require_auth: bool = True,
    ) -> Dict[str, Any]:
        url = f"{self._base_url()}{path}"
        headers = {
            "Accept": "application/json",
            "User-Agent": "AccountMagicBox/1.0",
        }
        if require_auth:
            token = self.config.api_token.strip()
            if not token:
                raise CloudSyncError("请先填写 API 访问令牌 (API_SECRET)")
            headers["Authorization"] = f"Bearer {token}"

        data_bytes = None
        if body is not None:
            data_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"

        req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8")
                parsed = json.loads(err_body)
                msg = parsed.get("error") or err_body
            except Exception:
                msg = err_body or exc.reason
            raise CloudSyncError(f"云端接口返回错误 ({exc.code})：{msg}") from exc
        except urllib.error.URLError as exc:
            raise CloudSyncError(f"无法连接到 Cloudflare 服务：{exc.reason}") from exc
        except Exception as exc:
            raise CloudSyncError(f"网络请求异常：{exc}") from exc

    def test_connection(self) -> Tuple[bool, str]:
        health = self._request("GET", "/api/health", require_auth=False)
        if not health.get("ok"):
            raise CloudSyncError("服务健康检查未通过")
        # Also verify Bearer token by listing backups
        backups = self.list_backups()
        return True, f"连接成功！当前空间共有 {len(backups)} 个加密备份快照。"

    def list_backups(self) -> List[Dict[str, Any]]:
        qs = urllib.parse.urlencode({"vault_id": self.config.vault_id or "default"})
        res = self._request("GET", f"/api/backups?{qs}", require_auth=True)
        return list(res.get("backups", []))

    def upload_backup(self, db: Database, passphrase: str) -> Dict[str, Any]:
        payload = db.export_payload_dict()
        encrypted_envelope, checksum = encrypt_backup(payload, passphrase)
        body = {
            "vault_id": self.config.vault_id or "default",
            "device_name": self.config.device_name or "My-PC",
            "record_count": len(payload.get("accounts", [])),
            "payload_encrypted": encrypted_envelope,
            "checksum": checksum,
        }
        return self._request("POST", "/api/backups", body=body, require_auth=True)

    def download_and_restore(
        self,
        db: Database,
        passphrase: str,
        backup_id: Optional[str] = None,
        replace_existing: bool = False,
    ) -> Tuple[int, Dict[str, Any]]:
        if backup_id:
            res = self._request("GET", f"/api/backups/{backup_id}", require_auth=True)
        else:
            qs = urllib.parse.urlencode({"vault_id": self.config.vault_id or "default"})
            res = self._request("GET", f"/api/backups/latest?{qs}", require_auth=True)

        backup = res.get("backup")
        if not backup:
            raise CloudSyncError("未找到可下载的备份数据")

        payload = decrypt_backup(
            envelope_str=backup["payload_encrypted"],
            passphrase=passphrase,
            expected_checksum=backup.get("checksum", ""),
        )
        imported_count = db.import_payload_dict(payload, replace_existing=replace_existing)
        return imported_count, backup

    def delete_backup(self, backup_id: str) -> None:
        self._request("DELETE", f"/api/backups/{backup_id}", require_auth=True)
