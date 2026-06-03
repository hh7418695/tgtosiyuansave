import os
import asyncio
import logging
from logging.handlers import RotatingFileHandler
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes, CommandHandler
from telegram.constants import MessageEntityType
from siyuan_api import SiYuanAPI
from ai_api import AIApi

# 本地开发时自动加载 .env 文件（服务器上用 docker env/export 即可）
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ---------- 日志（文件轮转：单文件 10MB，保留 3 个备份） ----------
_log_dir = 'logs'
os.makedirs(_log_dir, exist_ok=True)

logger = logging.getLogger('bot')
logger.setLevel(logging.INFO)
logger.propagate = False

_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

_rotating = RotatingFileHandler(
    os.path.join(_log_dir, 'bot.log'), maxBytes=10 * 1024 * 1024, backupCount=3, encoding='utf-8'
)
_rotating.setFormatter(_formatter)
logger.addHandler(_rotating)

_console = logging.StreamHandler()
_console.setFormatter(_formatter)
logger.addHandler(_console)

# ---------- 初始化思源笔记 API ----------
siyuan = SiYuanAPI(
    api_url=os.getenv('SIYUAN_API_URL', ''),
    api_token=os.getenv('SIYUAN_API_TOKEN', ''),
    notebook_id=os.getenv('NOTEBOOK_ID', '')
)

# ---------- 初始化 AI API（可选） ----------
_ai_keys = ['AI_API_URL', 'AI_API_KEY', 'AI_MODEL']
_ai_available = all(os.getenv(k, '') and not os.getenv(k, '').startswith('your_') for k in _ai_keys)
ai_api = AIApi(os.getenv('AI_API_URL', ''), os.getenv('AI_API_KEY', ''), os.getenv('AI_MODEL', '')) if _ai_available else None
if _ai_available:
    logger.info("AI 标题生成已启用")
else:
    logger.info("AI 标题未配置，将使用默认标题（取前20字）")

# ---------- 用户白名单 ----------
_ALLOWED_IDS: set = set()
_raw_ids = os.getenv('ALLOWED_USER_IDS', '')
if _raw_ids and not _raw_ids.startswith('your_'):
    for uid in str(_raw_ids).split(','):
        uid = uid.strip()
        if uid.isdigit():
            _ALLOWED_IDS.add(int(uid))
if _ALLOWED_IDS:
    logger.info(f"用户白名单已启用: {len(_ALLOWED_IDS)} 个用户")
else:
    logger.info("用户白名单未配置，允许所有用户")

# ---------- 临时目录 ----------
TEMP_DIR = './temp_images'
os.makedirs(TEMP_DIR, exist_ok=True)

_DOC_PATH = os.getenv('DOCUMENT_PATH', '/Telegram消息')

# ---------- 多图合并（asyncio 单线程串行投递，同 chat 天然安全） ----------
_pending_groups: dict = {}

# ---------- 辅助函数 ----------

async def _download_telegram_file(file_arg, file_id: str, file_name: str = None) -> str:
    """下载 Telegram 文件到本地，返回路径"""
    tg_file = await file_arg.get_file()
    if file_name:
        ext = os.path.splitext(file_name)[1] or ''
    else:
        ext = '.jpg'
    path = os.path.join(TEMP_DIR, f"{file_id}{ext}")
    await tg_file.download_to_drive(path)
    logger.info(f"文件已下载: {path}")
    return path


def _convert_entities_to_markdown(text: str, entities: tuple) -> str:
    """将 Telegram 消息实体中的链接转为 Markdown [文本](url)"""
    if not entities or not text:
        return text
    link_entities = [e for e in entities if e.type in (MessageEntityType.TEXT_LINK, MessageEntityType.URL)]
    if not link_entities:
        return text
    chars = list(text)
    for e in sorted(link_entities, key=lambda e: e.offset, reverse=True):
        span_text = text[e.offset:e.offset + e.length]
        url = e.url if e.type == MessageEntityType.TEXT_LINK else span_text
        chars[e.offset:e.offset + e.length] = [f"[{span_text}]({url})"]
    return ''.join(chars)


def _get_default_title(text: str, has_media: bool) -> str:
    """无 AI 时的默认标题"""
    if text:
        title = text[:20].replace('\n', ' ').strip()
        if len(text) > 20:
            title += "..."
    else:
        title = "图片消息" if has_media else "无内容消息"
    return title


def _is_allowed(user_id: int) -> bool:
    """检查用户是否在白名单"""
    if not _ALLOWED_IDS:
        return True
    return user_id in _ALLOWED_IDS


def _build_forward_info(message) -> str:
    """构建转发来源信息（如果有）"""
    fwd = message.forward_origin
    if fwd is None:
        fwd = getattr(message, 'forward_from', None)  # 兼容旧版
    if fwd is None:
        return ""
    # 新版 forward_origin 结构
    if hasattr(fwd, 'sender_user_name') and fwd.sender_user_name:
        return f"*转发自: {fwd.sender_user_name}*"
    if hasattr(fwd, 'sender_name') and fwd.sender_name:
        return f"*转发自: {fwd.sender_name}*"
    # 旧版 forward_from
    if hasattr(fwd, 'first_name'):
        name = fwd.first_name
        if fwd.username:
            name += f" (@{fwd.username})"
        return f"*转发自: {name}*"
    return ""


def _build_status_text() -> str:
    """构建 /status 输出"""
    lines = [
        "📊 **Bot 状态**",
        "",
        f"• SiYuan: {os.getenv('SIYUAN_API_URL', '')}",
        f"• 笔记本: {os.getenv('NOTEBOOK_ID', '')}",
        f"• 存放路径: {os.getenv('DOCUMENT_PATH', '/')}",
        f"• AI 标题: {'启用' if ai_api else '关闭'}",
        f"• 白名单: {f'{len(_ALLOWED_IDS)} 个用户' if _ALLOWED_IDS else '关闭'}",
    ]
    return "\n".join(lines)


# ---------- 媒体组后台任务 ----------

async def _flush_media_group(media_group_id: str):
    """延迟后合并同一 media_group 的所有文件保存为一个文档"""
    await asyncio.sleep(2.5)
    group = _pending_groups.pop(media_group_id, None)
    if group is None:
        return

    text = group['text']
    file_paths = group['file_paths']
    message = group['message']

    try:
        has_media = len(file_paths) > 0

        if ai_api:
            title = ai_api.generate_title(text, has_images=has_media)
        else:
            title = _get_default_title(text, has_media)

        logger.info(f"媒体组 {media_group_id}: {len(file_paths)} 个文件, 标题={title}")

        success = siyuan.create_message_document(
            doc_path_prefix=_DOC_PATH,
            title=title,
            text=text,
            image_paths=file_paths if file_paths else None
        )
        if success:
            await message.reply_text(f"✅ 已保存为新文档\n标题: {title}")
        else:
            await message.reply_text("❌ 保存失败，请检查思源笔记配置")
            logger.error(f"媒体组 {media_group_id} 保存失败")
    except Exception as e:
        logger.error(f"媒体组 {media_group_id} 保存异常: {e}", exc_info=True)
        await message.reply_text("❌ 保存媒体组消息时出错")
    finally:
        for p in file_paths:
            if os.path.exists(p):
                os.remove(p)


# ---------- 消息处理器 ----------

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """统一处理消息：文本 / 图片 / 文件，每条消息创建独立文档"""
    message = update.message

    if not _is_allowed(message.from_user.id):
        return

    # ── 多图合并 ──
    media_group_id = getattr(message, 'media_group_id', None)
    if media_group_id:
        try:
            if media_group_id not in _pending_groups:
                caption = _convert_entities_to_markdown(message.caption or '', message.caption_entities)
                _pending_groups[media_group_id] = {
                    'text': caption,
                    'file_paths': [],
                    'message': message,
                }
                asyncio.create_task(_flush_media_group(media_group_id))
            if message.caption and not _pending_groups[media_group_id]['text']:
                _pending_groups[media_group_id]['text'] = _convert_entities_to_markdown(
                    message.caption, message.caption_entities)
            if message.photo:
                path = await _download_telegram_file(message.photo[-1], message.photo[-1].file_id)
            elif message.document:
                doc = message.document
                path = await _download_telegram_file(doc, doc.file_id, doc.file_name)
            else:
                return
            _pending_groups[media_group_id]['file_paths'].append(path)
            return
        except Exception as e:
            logger.error(f"媒体组消息缓存失败: {e}")
            return

    # ── 单条消息 ──
    try:
        text_content = ""
        file_paths = []

        # 文本
        if message.text:
            text_content = _convert_entities_to_markdown(message.text, message.entities)
        elif message.caption:
            text_content = _convert_entities_to_markdown(message.caption, message.caption_entities)

        # 转发来源
        fwd_info = _build_forward_info(message)
        if fwd_info:
            text_content = f"{fwd_info}\n\n{text_content}" if text_content else fwd_info

        # 图片
        if message.photo:
            photo = message.photo[-1]
            file_paths.append(await _download_telegram_file(photo, photo.file_id))

        # 文档（所有类型）
        elif message.document:
            doc = message.document
            path = await _download_telegram_file(doc, doc.file_id, doc.file_name)
            mime = doc.mime_type or ''
            if mime.startswith('image/'):
                file_paths.append(path)
            else:
                # 非图片文件：上传到思源后生成链接
                siyuan_path = siyuan.upload_image(path)
                if siyuan_path:
                    link = f"[📎 {doc.file_name or '附件'}]({siyuan_path})"
                    text_content = f"{text_content}\n\n{link}" if text_content else link
                else:
                    tip = f"*[文件 {doc.file_name or '附件'} 上传失败]*"
                    text_content = f"{text_content}\n\n{tip}" if text_content else tip
                try:
                    os.remove(path)
                except OSError:
                    pass

        if not text_content and not file_paths:
            await message.reply_text("⚠️ 暂不支持此类型的消息")
            return

        # 标题
        has_media = len(file_paths) > 0
        if ai_api:
            logger.info("正在使用 AI 生成标题...")
            title = ai_api.generate_title(text_content, has_images=has_media)
        else:
            title = _get_default_title(text_content, has_media)
        logger.info(f"标题: {title}")

        # 保存
        success = siyuan.create_message_document(
            doc_path_prefix=_DOC_PATH,
            title=title,
            text=text_content,
            image_paths=file_paths if file_paths else None
        )

        for p in file_paths:
            if os.path.exists(p):
                os.remove(p)

        if success:
            await message.reply_text(f"✅ 已保存为新文档\n标题: {title}")
            logger.info(f"消息已保存，标题: {title}")
        else:
            await message.reply_text("❌ 保存失败，请检查思源笔记配置")
            logger.error("保存消息失败")

    except Exception as e:
        logger.error(f"处理消息时出错: {e}", exc_info=True)
        await message.reply_text(f"❌ 处理消息时出错: {str(e)}")


# ---------- 命令 ----------

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """处理 /start 命令"""
    if not _is_allowed(update.message.from_user.id):
        return
    await update.message.reply_text("""\
👋 欢迎使用 Telegram 转思源笔记 Bot！

📝 发送文字 / 图片 / 文件给我，每条消息自动保存为思源笔记中的一个独立文档。

🔹 /help — 查看详细帮助
🔹 /status — 查看 Bot 运行状态""")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """处理 /help 命令"""
    if not _is_allowed(update.message.from_user.id):
        return
    await update.message.reply_text("""\
📖 **使用帮助**

• 直接发送文本 → 保存为独立文档，文档名 = 标题
• 发送图片 → 图片嵌入文档
• 发送多张图片 → 自动合并到同一文档
• 发送文件 → 图片嵌入文档，其他文件生成下载链接
• 转发消息 → 自动标注转发来源
• 标题：AI 自动生成（≤10字），未配置则取前20字
• 文档名格式：日期_时间_标题
• /status — 查看当前配置
• /help — 显示本帮助""")


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """处理 /status 命令"""
    if not _is_allowed(update.message.from_user.id):
        return
    await update.message.reply_text(_build_status_text())


# ---------- 入口 ----------

def main():
    token = os.getenv('TELEGRAM_BOT_TOKEN', '')
    if not token or token.startswith('your_'):
        print('❌ 未检测到 TELEGRAM_BOT_TOKEN。请创建 .env 文件：')
        print('   cp .env.example .env && nano .env')
        return
    application = Application.builder().token(token).build()

    application.add_handler(MessageHandler(
        (filters.TEXT | filters.PHOTO | filters.Document.ALL) & ~filters.COMMAND,
        handle_message
    ))
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("status", status_command))

    logger.info("Bot 启动中...")
    logger.info(f"文档存放位置: {os.getenv('NOTEBOOK_ID', '')}{_DOC_PATH}")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
