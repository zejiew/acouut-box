/**
 * Account Magic Box - Cloudflare Workers + D1 Encrypted Backup API
 *
 * Security model:
 * 1. Transport: HTTPS enforced by Cloudflare Workers.
 * 2. Auth: Bearer token compared in constant time against env.API_SECRET.
 * 3. Data confidentiality & integrity: Payloads are encrypted client-side with
 *    PBKDF2-HMAC-SHA256 + AES-256-GCM before upload. This Worker never sees
 *    plaintext credentials or the user's encryption passphrase.
 */

const MAX_PAYLOAD_BYTES = 10 * 1024 * 1024; // 10 MB
const MAX_SNAPSHOTS_PER_VAULT = 30;

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
}

async function timingSafeEqualStr(a, b) {
  const enc = new TextEncoder();
  const aHash = await crypto.subtle.digest("SHA-256", enc.encode(a));
  const bHash = await crypto.subtle.digest("SHA-256", enc.encode(b));
  const aBytes = new Uint8Array(aHash);
  const bBytes = new Uint8Array(bHash);
  let diff = 0;
  for (let i = 0; i < aBytes.length; i++) {
    diff |= aBytes[i] ^ bBytes[i];
  }
  return diff === 0;
}

async function authorize(request, env) {
  if (!env.API_SECRET || env.API_SECRET.length < 16) {
    return {
      ok: false,
      response: jsonResponse(
        { error: "Server misconfigured: API_SECRET is missing or too short (min 16 chars)." },
        500
      ),
    };
  }

  const authHeader = request.headers.get("Authorization") || "";
  if (!authHeader.startsWith("Bearer ")) {
    return { ok: false, response: jsonResponse({ error: "Unauthorized" }, 401) };
  }

  const token = authHeader.slice(7).trim();
  const valid = await timingSafeEqualStr(token, env.API_SECRET);
  if (!valid) {
    return { ok: false, response: jsonResponse({ error: "Forbidden" }, 403) };
  }

  return { ok: true };
}

function sanitizeVaultId(raw) {
  const cleaned = String(raw || "default").trim();
  if (!/^[a-zA-Z0-9_-]{1,64}$/.test(cleaned)) {
    return null;
  }
  return cleaned;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const { pathname } = url;
    const method = request.method.toUpperCase();

    // Public health check
    if (pathname === "/api/health" && method === "GET") {
      return jsonResponse({ ok: true, service: "account-magic-box-sync" });
    }

    // All backup routes require Bearer token auth
    if (!pathname.startsWith("/api/backups")) {
      return jsonResponse({ error: "Not Found" }, 404);
    }

    const auth = await authorize(request, env);
    if (!auth.ok) {
      return auth.response;
    }

    try {
      // POST /api/backups -> Upload a new encrypted backup snapshot
      if (pathname === "/api/backups" && method === "POST") {
        const contentLength = Number(request.headers.get("Content-Length") || 0);
        if (contentLength > MAX_PAYLOAD_BYTES) {
          return jsonResponse({ error: "Payload too large (max 10 MB)" }, 413);
        }

        const rawText = await request.text();
        if (rawText.length > MAX_PAYLOAD_BYTES) {
          return jsonResponse({ error: "Payload too large (max 10 MB)" }, 413);
        }

        let body;
        try {
          body = JSON.parse(rawText);
        } catch {
          return jsonResponse({ error: "Invalid JSON body" }, 400);
        }

        const vaultId = sanitizeVaultId(body.vault_id);
        if (!vaultId) {
          return jsonResponse(
            { error: "Invalid vault_id (only letters, numbers, _ and -, max 64 chars)" },
            400
          );
        }

        const payloadEncrypted = body.payload_encrypted;
        const checksum = String(body.checksum || "").trim();
        const deviceName = String(body.device_name || "").trim().slice(0, 80);
        const recordCount = Math.max(0, Number.parseInt(body.record_count, 10) || 0);

        if (typeof payloadEncrypted !== "string" || payloadEncrypted.length < 32 || !checksum) {
          return jsonResponse({ error: "Missing payload_encrypted or checksum" }, 400);
        }

        const id = crypto.randomUUID();
        const createdAt = new Date().toISOString();

        await env.DB.prepare(
          `INSERT INTO vault_backups
           (id, vault_id, device_name, record_count, payload_encrypted, checksum, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)`
        )
          .bind(id, vaultId, deviceName, recordCount, payloadEncrypted, checksum, createdAt)
          .run();

        // Keep only the latest MAX_SNAPSHOTS_PER_VAULT backups per vault_id
        await env.DB.prepare(
          `DELETE FROM vault_backups
           WHERE vault_id = ?
             AND id NOT IN (
               SELECT id FROM vault_backups
               WHERE vault_id = ?
               ORDER BY created_at DESC
               LIMIT ?
             )`
        )
          .bind(vaultId, vaultId, MAX_SNAPSHOTS_PER_VAULT)
          .run();

        return jsonResponse(
          {
            ok: true,
            id,
            vault_id: vaultId,
            device_name: deviceName,
            record_count: recordCount,
            checksum,
            created_at: createdAt,
          },
          201
        );
      }

      // GET /api/backups -> List backup metadata for a vault
      if (pathname === "/api/backups" && method === "GET") {
        const vaultId = sanitizeVaultId(url.searchParams.get("vault_id"));
        if (!vaultId) {
          return jsonResponse({ error: "Invalid vault_id" }, 400);
        }

        const { results } = await env.DB.prepare(
          `SELECT id, vault_id, device_name, record_count, checksum, created_at,
                  LENGTH(payload_encrypted) AS payload_size
           FROM vault_backups
           WHERE vault_id = ?
           ORDER BY created_at DESC
           LIMIT ?`
        )
          .bind(vaultId, MAX_SNAPSHOTS_PER_VAULT)
          .all();

        return jsonResponse({ ok: true, backups: results || [] });
      }

      // GET /api/backups/latest -> Download the latest encrypted backup
      if (pathname === "/api/backups/latest" && method === "GET") {
        const vaultId = sanitizeVaultId(url.searchParams.get("vault_id"));
        if (!vaultId) {
          return jsonResponse({ error: "Invalid vault_id" }, 400);
        }

        const row = await env.DB.prepare(
          `SELECT id, vault_id, device_name, record_count, payload_encrypted, checksum, created_at
           FROM vault_backups
           WHERE vault_id = ?
           ORDER BY created_at DESC
           LIMIT 1`
        )
          .bind(vaultId)
          .first();

        if (!row) {
          return jsonResponse({ error: "No backups found for this vault" }, 404);
        }

        return jsonResponse({ ok: true, backup: row });
      }

      // GET /api/backups/:id or DELETE /api/backups/:id
      const match = pathname.match(/^\/api\/backups\/([a-zA-Z0-9-]+)$/);
      if (match) {
        const backupId = match[1];

        if (method === "GET") {
          const row = await env.DB.prepare(
            `SELECT id, vault_id, device_name, record_count, payload_encrypted, checksum, created_at
             FROM vault_backups
             WHERE id = ?`
          )
            .bind(backupId)
            .first();

          if (!row) {
            return jsonResponse({ error: "Backup not found" }, 404);
          }
          return jsonResponse({ ok: true, backup: row });
        }

        if (method === "DELETE") {
          const res = await env.DB.prepare(`DELETE FROM vault_backups WHERE id = ?`)
            .bind(backupId)
            .run();
          return jsonResponse({ ok: true, deleted: res.meta?.changes || 0 });
        }
      }

      return jsonResponse({ error: "Method Not Allowed" }, 405);
    } catch (err) {
      return jsonResponse({ error: "Internal Server Error", detail: String(err) }, 500);
    }
  },
};
