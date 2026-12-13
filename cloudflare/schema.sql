-- Cloudflare D1 schema for Account Magic Box encrypted cloud backups
CREATE TABLE IF NOT EXISTS vault_backups (
    id TEXT PRIMARY KEY,
    vault_id TEXT NOT NULL DEFAULT 'default',
    device_name TEXT NOT NULL DEFAULT '',
    record_count INTEGER NOT NULL DEFAULT 0,
    payload_encrypted TEXT NOT NULL,
    checksum TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_vault_backups_vault_created
    ON vault_backups (vault_id, created_at DESC);
