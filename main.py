# 📂 main.py - الإصدار المصحح
import logging
import traceback
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)

import config
from db_manager import init_db, list_publishers
from handlers_user import start_cmd, help_cmd, handle_message, handle_document
from handlers_admin import admin_cmd  # ✅ استيراد من الملف الصحيح
from handlers_router import callback_router
from keyboards import back_to_admin_kb

# ---------------- إعدادات اللوغ ----------------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)


# ---------------- معالج الأخطاء العام ----------------
async def global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    """معالج الأخطاء العام للبوت"""
    logger.error(msg="Exception occurred:", exc_info=context.error)

    if update and hasattr(update, 'effective_message'):
        try:
            await update.effective_message.reply_text(
                "❌ حدث خطأ غير متوقع. تم إبلاغ المطور."
            )
        except Exception:
            pass

    # إرسال تفاصيل الخطأ للمطور
    error_trace = traceback.format_exc()
    if config.ADMIN_IDS:
        developer_id = list(config.ADMIN_IDS)[0]
        try:
            await context.bot.send_message(
                chat_id=developer_id,
                text=f"🚨 خطأ في البوت:\n\n{error_trace[:4000]}"
            )
        except Exception:
            logger.error("Failed to send error message to developer")


# ---------------- Main ----------------
def main():
    try:
        # تهيئة قاعدة البيانات
        init_db()
        config.PUBLISHER_IDS = set(list_publishers())
        logger.info("✅ قاعدة البيانات مهيئة وجاهزة")

        # إنشاء التطبيق
        application = Application.builder().token(config.BOT_TOKEN).build()
        logger.info("✅ تطبيق البوت تم إنشاؤه")

        # الأوامر
        application.add_handler(CommandHandler("start", start_cmd))
        application.add_handler(CommandHandler("help", help_cmd))
        application.add_handler(CommandHandler("admin", admin_cmd))
        logger.info("✅ معالجات الأوامر مضافّة")

        # الأزرار (CallbackQuery)
        application.add_handler(CallbackQueryHandler(callback_router))
        logger.info("✅ معالج الأزرار مضاف")

        # استقبال الملفات
        application.add_handler(MessageHandler(filters.Document.ALL, handle_document))
        logger.info("✅ معالج الملفات مضاف")

        # استقبال النصوص
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        logger.info("✅ معالج النصوص مضاف")

        # معالجة الأخطاء
        application.add_error_handler(global_error_handler)
        logger.info("✅ معالج الأخطاء مضاف")

        # تشغيل البوت
        logger.info("🤖 البوت يعمل الآن...")
        application.run_polling(allowed_updates=Update.ALL_TYPES)

    except Exception as e:
        logger.critical(f"❌ فشل تشغيل البوت: {e}")
        print(f"خطأ حرج: {e}")


if __name__ == "__main__":
    main()