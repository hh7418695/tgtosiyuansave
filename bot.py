import os
import logging
from datetime import datetime
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes, CommandHandler
from siyuan_api import SiYuanAPI
from ai_api import AIApi
import config

# 配置日志
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# 初始化思源笔记 API
siyuan = SiYuanAPI(
    api_url=config.SIYUAN_API_URL,
    api_token=config.SIYUAN_API_TOKEN,
    notebook_id=config.NOTEBOOK_ID
)

# 初始化 AI API
ai_api = AIApi(
    api_url=config.AI_API_URL,
    api_key=config.AI_API_KEY,
    model=config.AI_MODEL
)

# 创建临时目录用于存储下载的图片
TEMP_DIR = './temp_images'
os.makedirs(TEMP_DIR, exist_ok=True)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    统一处理所有类型的消息（文本、图片、文档）
    将一次转发的所有内容作为一个整体块保存
    """
    try:
        message = update.message
        time_str = datetime.fromtimestamp(message.date.timestamp()).strftime("%Y-%m-%d %H:%M:%S")

        # 收集消息内容
        text_content = ""
        image_paths = []

        # 添加发送者信息
        sender_info = f"**发送者:** {message.from_user.first_name}"
        if message.from_user.username:
            sender_info += f" (@{message.from_user.username})"

        # 处理文本内容
        if message.text:
            text_content = message.text
        elif message.caption:
            text_content = message.caption

        # 处理图片
        if message.photo:
            photo = message.photo[-1]
            photo_file = await photo.get_file()
            photo_path = os.path.join(TEMP_DIR, f"{photo.file_id}.jpg")
            await photo_file.download_to_drive(photo_path)
            image_paths.append(photo_path)
            logger.info(f"图片已下载: {photo_path}")

        # 处理文档（图片类型）
        elif message.document and message.document.mime_type and message.document.mime_type.startswith('image/'):
            document = message.document
            doc_file = await document.get_file()
            file_ext = os.path.splitext(document.file_name)[1] or '.jpg'
            doc_path = os.path.join(TEMP_DIR, f"{document.file_id}{file_ext}")
            await doc_file.download_to_drive(doc_path)
            image_paths.append(doc_path)
            logger.info(f"文档已下载: {doc_path}")

        # 如果既没有文本也没有图片，跳过
        if not text_content and not image_paths:
            await message.reply_text("⚠️ 暂不支持此类型的消息")
            return

        # 组合完整内容（包含发送者信息）
        full_content = f"{sender_info}\n\n{text_content}" if text_content else sender_info

        # 使用 AI 生成标题
        logger.info("正在使用 AI 生成标题...")
        title = ai_api.generate_title(full_content, has_images=len(image_paths) > 0)
        logger.info(f"生成的标题: {title}")

        # 获取或创建文档
        doc_id = siyuan.get_or_create_document(config.DOCUMENT_PATH, "Telegram 保存")

        # 保存消息块
        success = siyuan.append_message_block(
            doc_id=doc_id,
            title=title,
            text=full_content,
            image_paths=image_paths if image_paths else None,
            time_str=time_str
        )

        # 清理临时文件
        for image_path in image_paths:
            if os.path.exists(image_path):
                os.remove(image_path)
                logger.info(f"已删除临时文件: {image_path}")

        if success:
            await message.reply_text(f"✅ 已保存到思源笔记\n标题: {title}")
            logger.info(f"消息已保存，标题: {title}")
        else:
            await message.reply_text("❌ 保存失败，请检查思源笔记配置")
            logger.error("保存消息失败")

    except Exception as e:
        logger.error(f"处理消息时出错: {e}", exc_info=True)
        await message.reply_text(f"❌ 处理消息时出错: {str(e)}")


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """处理 /start 命令"""
    welcome_text = """
👋 欢迎使用 Telegram 转思源笔记 Bot！

📝 功能说明：
- 转发文本消息到此 Bot，会自动保存到思源笔记
- 转发图片到此 Bot，会自动上传并保存到思源笔记
- 支持图片说明文字
- 使用 AI 自动生成标题摘要

💡 使用方法：
1. 直接发送或转发消息给我
2. 消息会自动保存到思源笔记的 000-Inbox/telegram保存 中
3. 每条消息都会有 AI 生成的一句话标题

✨ 特点：
- 每次转发作为一个整体保存，不会显得混乱
- 自动识别图片和文本
- 记录发送者信息和时间

开始转发消息吧！
"""
    await update.message.reply_text(welcome_text)


def main():
    """主函数"""
    # 创建应用
    application = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()

    # 添加消息处理器（统一处理所有类型的消息）
    application.add_handler(MessageHandler(
        (filters.TEXT | filters.PHOTO | filters.Document.ALL) & ~filters.COMMAND,
        handle_message
    ))

    # 添加命令处理器
    application.add_handler(CommandHandler("start", start_command))

    # 启动 Bot
    logger.info("Bot 启动中...")
    logger.info(f"保存位置: {config.NOTEBOOK_ID}/{config.DOCUMENT_PATH}")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
