# Telegram 转思源笔记 Bot

将 Telegram 中的消息（文字 / 图片 / 文件）自动保存到思源笔记中。

## 功能特性

- ✅ 每条消息创建为独立文档，结构清晰
- ✅ 支持图片（含多图自动合并）
- ✅ 支持文件（PDF / 视频等生成下载链接）
- ✅ 支持转发消息（自动标注来源）
- ✅ Telegram 链接识别（转为可点击 Markdown 链接）
- ✅ AI 自动生成文档标题（可选，不配置则取前20字）
- ✅ 用户白名单（可选）

## 前置要求

- Docker 或 Python 3.8+
- 思源笔记（需开启 API）
- Telegram Bot Token

---

## 服务器部署（Docker，推荐）

### 1. 克隆项目

```bash
git clone <repo-url> && cd tgtosiyuansave
```

### 2. 创建配置文件

```bash
cp config.example.py config.py
nano config.py  # 填入真实配置
```

**注意：** 如果 Bot 和思源笔记在同一台服务器，`SIYUAN_API_URL` 用 `http://127.0.0.1:6806` 即可（Docker 使用 host 网络模式）。

### 3. 启动

```bash
docker compose up -d
```

### 4. 查看日志

```bash
docker compose logs -f
```

### 5. 更新

```bash
git pull && docker compose up -d --build
```

---

## 服务器部署（systemd）

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置
cp config.example.py config.py && nano config.py

# 3. 安装 systemd 服务
sudo cp telegram-siyuan-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now telegram-siyuan-bot@$USER
sudo systemctl status telegram-siyuan-bot@$USER
```

---

## 本地运行

```bash
pip install -r requirements.txt
cp config.example.py config.py  # 编辑填入真实信息
python bot.py
```

---

## 配置说明

```python
# 必填
TELEGRAM_BOT_TOKEN = "123456789:ABC..."      # @BotFather 获取
SIYUAN_API_URL = "http://127.0.0.1:6806"     # 思源笔记 API 地址
SIYUAN_API_TOKEN = "your_token"              # 思源笔记设置 → 关于 → API Token
NOTEBOOK_ID = "20240101000000-xxxxx"         # 运行 python get_notebook_id.py 查看
DOCUMENT_PATH = "/Telegram消息"               # 文档存放文件夹

# 可选
ALLOWED_USER_IDS = "123456789"               # 白名单，逗号分隔。不配置则允许所有用户
AI_API_URL = "https://api.openai.com/v1/..." # AI 标题生成（不配置则取前20字）
AI_API_KEY = "sk-..."
AI_MODEL = "gpt-4o-mini"
```

### 获取 Telegram Bot Token

1. Telegram 搜索 `@BotFather` → 发送 `/newbot`
2. 设置名称和用户名 → 获得 Token

### 获取思源笔记本 ID

```bash
python get_notebook_id.py
```

或右键笔记本 → 属性查看。

---

## Bot 命令

| 命令 | 说明 |
|------|------|
| `/start` | 欢迎信息 |
| `/help` | 使用帮助 |
| `/status` | 查看当前配置状态 |

---

## 文件结构

```
├── bot.py                    # 主程序
├── siyuan_api.py             # 思源笔记 API 封装
├── ai_api.py                 # AI 标题生成
├── get_notebook_id.py        # 获取笔记本 ID 工具
├── config.example.py         # 配置模板
├── requirements.txt          # Python 依赖
├── Dockerfile                # Docker 镜像
├── docker-compose.yml        # Docker 部署
├── telegram-siyuan-bot.service # systemd 模板
└── README.md
```

## 故障排除

### Bot 不响应
- 检查 Telegram Bot Token 是否正确
- 确认服务器能访问 Telegram API（无需额外代理）

### 保存到思源失败
- 确认思源笔记正在运行且 API 已开启
- Docker 部署：确认 `network_mode: host` 生效
- systemd 部署：确认 `SIYUAN_API_URL` 地址可达

### 图片 / 文件无法上传
- 检查思源磁盘空间
- 检查 `assets` 目录权限

## 技术栈

- `python-telegram-bot` · `requests` · 思源笔记 API · OpenAI 兼容 API（可选）

## 许可证

MIT
