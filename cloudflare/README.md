# 账号魔盒 — Cloudflare D1 云端加密备份服务

本目录包含可直接部署到 **Cloudflare Workers + D1** 的云端备份服务。

## 安全设计

1. **客户端端到端加密（零知识）**：
   - 上传前在桌面端使用 `PBKDF2-HMAC-SHA256`（600,000 次迭代 + 随机盐）派生 256 位密钥，再通过 `AES-256-GCM` 加密全部账号与自定义列结构。
   - 你的加密口令**绝不发送到云端**；Cloudflare D1 中仅存储无法还原的密文与校验和。
   - 下载解密时自动校验 GCM 认证标签与 SHA-256 校验和，防止任何中间人篡改或数据损坏。
2. **接口鉴权**：
   - 所有 `/api/backups*` 接口必须携带 `Authorization: Bearer <API_SECRET>`，服务端采用恒定时间比较（防时序攻击）。
   - `API_SECRET` 通过 `wrangler secret put` 加密存储在 Cloudflare 环境变量中，不写入代码或仓库。
3. **自动版本保留**：
   - 每个空间（`vault_id`）自动保留最近 30 个历史快照，防止误操作覆盖。

---

## 快速部署步骤

确保本机已安装 Node.js（>= 18），然后在 `cloudflare` 目录下执行：

### 1. 安装依赖并登录 Cloudflare
```bash
cd cloudflare
npm install
npx wrangler login
```

### 2. 创建 D1 数据库
```bash
npx wrangler d1 create account-magic-box-db
```
复制命令输出的 `database_id`，填入 [wrangler.toml](wrangler.toml) 的 `database_id = "..."` 中。

### 3. 初始化远程数据表
```bash
npm run db:init:remote
```

### 4. 设置 API 访问令牌（建议 32 位以上随机字符串）
```bash
npx wrangler secret put API_SECRET
```
在提示中输入你自定义的强随机令牌（后续需填入「账号魔盒」客户端的「API 访问令牌」一栏）。

### 5. 部署 Worker
```bash
npm run deploy
```
部署成功后，终端会输出类似 `https://account-magic-box-sync.<你的子域>.workers.dev` 的地址。

### 6. 在「账号魔盒」中连接
1. 打开「账号魔盒」，点击左侧 **「☁ 云端加密备份」**。
2. 填入 Worker 地址与 `API_SECRET`，点击 **「测试连接」**。
3. 输入你的本地端到端**加密口令**，即可一键加密上传或解密恢复！
