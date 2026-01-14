# Telegram 转思源笔记 Bot

将 Telegram 中的消息（文字和图片）自动转发并保存到思源笔记中。

## 功能特性

- ✅ 支持文本消息保存
- ✅ 支持图片消息保存
- ✅ 支持图片说明文字
- ✅ 自动按日期创建日记
- ✅ 记录消息发送者信息
- ✅ 支持转发消息

## 前置要求

1. Python 3.8 或更高版本
2. 思源笔记（需要开启 API）
3. Telegram Bot Token

## 安装步骤

### 1. 克隆或下载项目

```bash
cd tgtosiyuansave
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置文件

复制 `config.example.py` 为 `config.py`：

```bash
cp config.example.py config.py
```

然后编辑 `config.py` 文件，填入你的配置信息：

```python
# Telegram Bot Token
TELEGRAM_BOT_TOKEN = "your_telegram_bot_token_here"

# 思源笔记配置
SIYUAN_API_URL = "http://127.0.0.1:6806"
SIYUAN_API_TOKEN = "your_siyuan_api_token_here"

# 笔记本配置
NOTEBOOK_ID = "your_notebook_id"
```

## 获取配置信息

### 1. 获取 Telegram Bot Token

1. 在 Telegram 中搜索 `@BotFather`
2. 发送 `/newbot` 命令创建新机器人
3. 按照提示设置机器人名称和用户名
4. 创建成功后会获得 Bot Token

### 2. 获取思源笔记配置

#### 开启思源笔记 API

1. 打开思源笔记
2. 点击右上角设置 → 关于
3. 找到 "API Token" 并复制

#### 获取笔记本 ID

1. 在思源笔记中打开你想要保存消息的笔记本
2. 右键点击笔记本 → 属性
3. 在弹出的对话框中可以看到笔记本 ID

或者通过 SQL 查询：

打开思源笔记的 SQL 查询界面，执行：

```sql
SELECT * FROM blocks WHERE type='d' LIMIT 10;
```

在结果中可以看到 `box` 字段就是笔记本 ID。

## 运行程序

```bash
python bot.py
```

看到以下日志表示启动成功：

```
Bot 启动中...
```

## 使用方法

1. 在 Telegram 中找到你创建的 Bot
2. 发送 `/start` 命令查看欢迎信息
3. 直接发送文本消息或图片给 Bot
4. 或者转发任何消息给 Bot
5. Bot 会自动保存到思源笔记的日记中

## 文件结构

```
tgtosiyuansave/
├── bot.py                 # 主程序入口
├── siyuan_api.py          # 思源笔记 API 封装
├── config.example.py      # 配置文件示例
├── config.py              # 实际配置文件（需要自己创建）
├── requirements.txt       # Python 依赖
├── .gitignore            # Git 忽略文件
└── README.md             # 使用说明
```

## 注意事项

1. 确保思源笔记在运行状态
2. 确保思源笔记 API 已开启
3. 确保 Bot Token 和 API Token 配置正确
4. 图片会临时下载到 `temp_images` 目录，上传后自动删除
5. 消息会自动保存到 `/daily/YYYY-MM-DD` 路径下的日记中

## 故障排除

### Bot 无法启动

- 检查 Telegram Bot Token 是否正确
- 检查网络连接是否正常

### 无法保存到思源笔记

- 检查思源笔记是否在运行
- 检查 API Token 是否正确
- 检查笔记本 ID 是否正确
- 确认思源笔记 API 服务地址是否正确（默认 http://127.0.0.1:6806）

### 图片无法上传

- 检查思源笔记的 assets 目录是否有写入权限
- 检查磁盘空间是否充足

## 技术栈

- `python-telegram-bot`: Telegram Bot API 库
- `requests`: HTTP 请求库
- 思源笔记 API

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！
