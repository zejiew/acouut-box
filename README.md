# 账号魔盒（Account Magic Box）

一款基于 **Python + PySide6** 打造的**纯白极简风格**本地账号与凭证管理桌面应用，支持**自由自定义记录列**、**本地 SQLite 免密即用**，并内置基于 **Cloudflare Workers + D1** 的**端到端加密云端备份**方案。

---

## 目录

- [核心特性](#核心特性)
- [项目构成](#项目构成)
- [安全架构说明](#安全架构说明)
- [快速开始（本地运行）](#快速开始本地运行)
- [使用方法](#使用方法)
- [打包为 Windows 单文件 EXE](#打包为-windows-单文件-exe)
- [Cloudflare D1 云端加密备份部署步骤](#cloudflare-d1-云端加密备份部署步骤)
- [注意事项](#注意事项)

---

## 核心特性

- **纯白极简现代 UI**：浅色清爽界面，无多余视觉干扰，支持 Windows 高清图标与任务栏标识。
- **内置常用字段 + 无限自定义列**：
  - 默认内置：`平台 / 名称`、`账号 / 邮箱`、`密码`、`关联域名`、`Token / Key`、`备注`。
  - 支持随时新增任意自定义列（如 `2FA 密钥`、`绑定手机`、`到期时间`、`服务器 IP`、`恢复码` 等），支持设置列类型（普通文本 / 敏感信息隐藏 / 域名链接 / 多行文本）、调整顺序、隐藏或删除。
- **敏感信息保护与快捷操作**：
  - 密码、Token 等敏感字段在主表格中默认掩码显示（`••••••••••••`），顶部可一键切换全局显隐。
  - 右键任意单元格一键复制原文（即使处于隐藏状态）；链接字段支持直接调用默认浏览器打开。
  - 账号编辑弹窗内置 **16 位强随机密码生成器**。
- **分类筛选与全局实时搜索**：支持自定义分类管理，跨所有内置与自定义字段实时检索（快捷键 `Ctrl+F` 搜索，`Ctrl+N` 新建）。
- **本地 SQLite 存储 + JSON/CSV 导入导出**：开箱即用，数据持久化在本地 `data/account_box.db`，支持带完整自定义列结构的 JSON 备份以及 CSV 表格互导。
- **Cloudflare D1 端到端加密云备份**：客户端本地使用 `PBKDF2-HMAC-SHA256 + AES-256-GCM` 加密后上传至个人 Cloudflare D1 数据库，自动保留最近 30 个历史快照，支持跨设备解密恢复。

---

## 项目构成

```text
账号魔盒/
├── main.py                      # 应用主入口（加载主题、图标、Windows 任务栏 AppID）
├── requirements.txt             # Python 依赖清单（PySide6、cryptography）
├── 启动账号魔盒.bat              # Windows 无黑框双击启动脚本
├── 账号魔盒.spec                 # PyInstaller 单文件打包配置
├── assets/
│   ├── app_icon.ico             # 多分辨率 Windows 应用与 EXE 图标（16x16 ~ 256x256）
│   └── app_icon.png             # 应用侧边栏品牌图标
├── app/
│   ├── database.py              # SQLite 数据访问层（动态列 Schema、账号 CRUD、JSON/CSV 互导）
│   ├── crypto.py                # 端到端加解密模块（zlib + PBKDF2-SHA256 + AES-256-GCM）
│   ├── cloud_sync.py            # Cloudflare 云备份 HTTP 客户端与本地连接配置管理
│   ├── styles.py                # 纯白极简 QSS 全局样式表
│   └── ui/
│       ├── main_window.py       # 主窗口（分类侧边栏、工具栏、动态表格、右键菜单）
│       ├── account_dialog.py    # 动态账号新增/编辑弹窗（含随机密码生成与快捷复制）
│       ├── column_dialog.py     # 自定义列管理弹窗（增删改、类型切换、排序、显隐）
│       ├── cloud_dialog.py      # Cloudflare 云端加密备份与历史快照管理弹窗
│       └── toast.py             # 底部轻量级操作提示组件
└── cloudflare/                  # 可独立部署的 Cloudflare Workers + D1 云端备份服务
    ├── src/index.js             # Worker API（Bearer Token 恒定时间鉴权、快照 CRUD、自动清理）
    ├── schema.sql               # Cloudflare D1 SQLite 建表与索引脚本
    ├── wrangler.toml            # Wrangler 部署与 D1 绑定配置
    ├── package.json             # 常用部署与数据库初始化脚本
    └── README.md                # 服务端专项部署说明
```

> 运行后会自动在程序同级目录下创建 `data/` 文件夹，包含本地数据库 `account_box.db` 及云端连接配置 `cloud_config.json`（该目录已在 `.gitignore` 中排除，不会被提交到仓库）。

---

## 安全架构说明

| 安全环节 | 实现方式 |
| :--- | :--- |
| **端到端加密（零知识）** | 上传云端前，先对 JSON 备份进行 `zlib` 压缩，再通过 `PBKDF2-HMAC-SHA256`（`600,000` 次迭代 + 每次随机 16 字节盐）派生 256 位密钥，使用 `AES-256-GCM`（随机 12 字节 Nonce + AAD 认证标签）加密。 |
| **口令不落盘、不上传** | 用户的端到端加密口令仅在内存中参与加解密，**既不会写入本地配置文件，也绝不会发送给 Cloudflare**。 |
| **完整性与防篡改校验** | 密文信封附带 SHA-256 校验和及 GCM 认证标签；下载解密时若口令错误或数据遭任何篡改，立即拒绝解密并报错。 |
| **云端接口鉴权** | 全程走 Cloudflare HTTPS；所有 `/api/backups*` 接口强制校验 `Authorization: Bearer <API_SECRET>`，Worker 端采用 SHA-256 恒定时间比对，防止时序攻击。 |
| **历史版本保护** | 每个空间（`vault_id`）在 D1 中自动保留最近 **30 个历史快照**，防止误覆盖导致数据丢失。 |

---

## 快速开始（本地运行）

### 环境要求
- Python **3.10+**（推荐 3.12）
- Windows / macOS / Linux（界面与 `.bat` 脚本针对 Windows 做了深度优化）

### 安装与运行
```bash
# 1. 克隆仓库
git clone https://github.com/zejiew/acouut-box.git
cd acouut-box

# 2. 安装 Python 依赖
pip install -r requirements.txt

# 3. 启动应用
python main.py
```
在 Windows 上，也可以直接双击根目录下的 `启动账号魔盒.bat` 无黑框启动。

---

## 使用方法

1. **新增 / 编辑账号**：
   - 点击右上角 **「+ 新建账号」**（或按 `Ctrl+N`）录入平台名称、账号、密码、关联域名、Token 及自定义字段。
   - 密码类字段支持一键生成 16 位强随机密码；URL 字段支持一键浏览器打开。
   - 在主表格中 **双击任意行** 即可快速编辑。
2. **自定义记录列**：
   - 点击左侧边栏 **「⚙ 自定义列管理」**。
   - 输入新列名称并选择类型（普通文本 / 敏感信息 / 域名链接 / 多行文本）即可新增列；支持随时重命名、上下调整列顺序、取消勾选隐藏内置列或删除自定义列。
3. **快捷复制与敏感信息显隐**：
   - **右键点击任意单元格**，可直接复制当前字段原文或展开「快捷复制字段」菜单复制该记录的任意非空字段。
   - 点击右上角 **「显示敏感信息 / 隐藏敏感信息」** 可全局切换密码与 Token 的明文/掩码状态。
4. **分类与搜索**：
   - 左侧切换分类（新增账号时也可在分类下拉框中直接输入新的分类名称）。
   - 顶部搜索框（`Ctrl+F`）支持跨所有内置与自定义字段实时模糊检索。
5. **本地导入与导出**：
   - 点击左侧 **「⇅ 导入 / 导出」**，支持导出/导入 JSON（完整保留自定义列结构）和 CSV 表格。
6. **云端加密备份与恢复**：
   - 点击左侧 **「☁ 云端加密备份」**，填入部署好的 Cloudflare Worker 地址与 `API_SECRET`，点击「测试连接」。
   - 输入本地端到端**加密口令**后即可加密上传；在任意设备恢复时支持选择 **「合并导入」**（保留本地数据并追加）或 **「覆盖恢复」**（完全还原为所选快照）。

---

## 打包为 Windows 单文件 EXE

如需自行编译独立的单文件 `.exe`（无需目标电脑安装 Python）：

```bash
pip install pyinstaller
pyinstaller --noconfirm --clean "账号魔盒.spec"
```

打包完成后，可执行文件位于 `dist/账号魔盒.exe`。
> 程序已内置 PyInstaller 冻结路径适配：运行 `.exe` 时，数据库会自动保存在与 `.exe` **同级目录**的 `data/account_box.db` 中，移动或升级时只需保留 `data/` 文件夹即可。

---

## Cloudflare D1 云端加密备份部署步骤

确保本机已安装 **Node.js (>= 18)**，并拥有免费的 Cloudflare 账号。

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
复制命令输出的 `database_id`，打开 `cloudflare/wrangler.toml` 并替换占位符：
```toml
[[d1_databases]]
binding = "DB"
database_name = "account-magic-box-db"
database_id = "填入你刚获取到的真实 database_id"
```

### 3. 初始化远程数据表
```bash
npm run db:init:remote
```

### 4. 配置 API 访问令牌（Secret）
设置一个强随机字符串（至少 16 位，建议 32 位以上）作为服务端访问令牌：
```bash
npx wrangler secret put API_SECRET
```

### 5. 部署 Worker 到 Cloudflare 边缘网络
```bash
npm run deploy
```
部署成功后，终端会返回类似以下地址：
```text
https://account-magic-box-sync.<你的子域>.workers.dev
```
将该地址与步骤 4 设置的 `API_SECRET` 填入桌面端 **「☁ 云端加密备份」** 即可开始使用。

---

## 注意事项

1. **牢记端到端加密口令**：云端备份采用真正的零知识加密，**如果忘记加密口令，任何人都无法解密还原云端密文**（包括 Cloudflare 管理员与开发者本人），请务必妥善保管口令。
2. **区分两个密钥**：
   - `API_SECRET`：用于验证你有权访问自己的 Cloudflare Worker 接口（保存在 Cloudflare Secret 与本地 `data/cloud_config.json` 中）。
   - **端到端加密口令**：用于在本地对备份内容进行 AES-256-GCM 加解密（**不保存、不上传**），建议两者使用完全不同的强密码。
3. **本地数据库免密存储提醒**：桌面端为追求打开即用的体验，本地 `data/account_box.db` 采用 SQLite 明文存储。**请勿将 `data/` 目录上传至公开网盘或 Git 仓库**，并确保本机系统具备锁屏密码保护。
4. **防误操作覆盖**：恢复云端备份时，若选择 **「覆盖恢复」** 会清空当前本地所有记录与列定义；建议在执行覆盖恢复前先导出一次本地 JSON 备份或确认当前无需保留本地改动。
5. **自定义域名建议**：部分网络环境下访问 `*.workers.dev` 可能不稳定，建议在 Cloudflare 控制台为该 Worker 绑定一个你自己的自定义域名（Workers & Pages → Settings → Domains & Routes），然后在客户端填写自定义域名即可稳定同步。
