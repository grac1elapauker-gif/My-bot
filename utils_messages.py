# 📂 utils_messages.py - الإصدار المحسن
import os
import logging
from telegram import Update
from telegram.ext import ContextTypes
from html import escape
import config
from db_manager import get_about_text, update_about_text

# إعداد اللوجر
logger = logging.getLogger(__name__)


def read_about_text() -> str:
    """
    قراءة نص 'عن البوت' من قاعدة البيانات أو الملف
    يرجع نصاً آمناً للعرض في التلجرام
    """
    try:
        # المحاولة الأولى: من قاعدة البيانات
        db_text = get_about_text()
        if db_text:
            return sanitize_telegram_text(db_text)

        # المحاولة الثانية: من الملف
        path = config.ABOUT_FILE_PATH
        default = "بوت تعليمي لإدارة ومشاركة الملفات. تواصل مع المطور للمزيد."

        if not os.path.exists(path):
            try:
                # إنشاء الملف بالنص الافتراضي
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(default)
                return sanitize_telegram_text(default)
            except Exception as e:
                logger.error(f"Failed to create about file: {e}")
                return sanitize_telegram_text(default)

        try:
            with open(path, "r", encoding="utf-8") as f:
                file_content = f.read()
                return sanitize_telegram_text(file_content)
        except Exception as e:
            logger.error(f"Failed to read about file: {e}")
            return sanitize_telegram_text(default)

    except Exception as e:
        logger.error(f"Error in read_about_text: {e}")
        return "بوت تعليمي لإدارة ومشاركة الملفات. تواصل مع المطور للمزيد."


def write_about_text(text: str) -> bool:
    """
    كتابة نص 'عن البوت' إلى قاعدة البيانات والملف
    مع التحقق من الطول والمعالجة الآمنة
    """
    try:
        # التحقق من الطول (حد التلجرام 4096 حرف)
        if len(text) > 4000:
            text = text[:4000]
            logger.warning("About text truncated to 4000 characters")

        # تنظيف النص
        cleaned_text = sanitize_input_text(text)

        # المحاولة الأولى: حفظ في قاعدة البيانات
        db_success = update_about_text(cleaned_text)

        # المحاولة الثانية: حفظ في الملف
        file_success = False
        try:
            os.makedirs(os.path.dirname(config.ABOUT_FILE_PATH), exist_ok=True)
            with open(config.ABOUT_FILE_PATH, "w", encoding="utf-8") as f:
                f.write(cleaned_text)
            file_success = True
        except Exception as e:
            logger.error(f"Failed to write about file: {e}")

        return db_success or file_success

    except Exception as e:
        logger.error(f"Error in write_about_text: {e}")
        return False


def sanitize_telegram_text(text: str, max_length: int = 4096) -> str:
    """
    تنظيف النص للعرض الآمن في التلجرام
    مع تقطيع إلى الطول المسموح
    """
    if not text:
        return ""

    # الهروب من الأحخاص الخاصة في HTML
    safe_text = escape(text)

    # تقطيع النص إذا تجاوز الحد
    if len(safe_text) > max_length:
        safe_text = safe_text[:max_length - 3] + "..."
        logger.warning(f"Text truncated to {max_length} characters")

    return safe_text


def sanitize_input_text(text: str) -> str:
    """
    تنظيف النص المدخل من المستخدم
    """
    if not text:
        return ""

    # إزالة المسافات الزائدة
    cleaned = ' '.join(text.strip().split())

    # إزالة الأحرف غير المرغوبة (اختياري)
    # cleaned = re.sub(r'[^\w\s\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\.\,\-\!\%\(\)]', '', cleaned)

    return cleaned


async def check_subscription(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """
    التحقق من اشتراك المستخدم في جميع القنوات الإلزامية
    """
    try:
        from utils import is_user_subscribed_to_all
        is_subscribed, _ = await is_user_subscribed_to_all(context, user_id)
        return is_subscribed
    except Exception as e:
        logger.error(f"Error in check_subscription: {e}")
        return False


async def send_message(update: Update, context: ContextTypes.DEFAULT_TYPE,
                       text: str, reply_markup=None, parse_mode="HTML",
                       max_length: int = 4096) -> bool:
    """
    إرسال رسالة مع التعامل مع الأخطاء والطول الزائد
    """
    try:
        # تنظيف النص والتأكد من الطول المناسب
        safe_text = sanitize_telegram_text(text, max_length)

        if hasattr(update, 'callback_query') and update.callback_query:
            # تحرير الرسالة الحالية إذا كانت callback query
            await update.callback_query.message.edit_text(
                safe_text,
                reply_markup=reply_markup,
                parse_mode=parse_mode
            )
        else:
            # إرسال رسالة جديدة
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=safe_text,
                reply_markup=reply_markup,
                parse_mode=parse_mode
            )
        return True

    except Exception as e:
        logger.error(f"Error in send_message: {e}")

        # محاولة إرسال رسالة خطأ بديلة
        try:
            error_msg = "❌ حدث خطأ في إرسال الرسالة. يرجى المحاولة مرة أخرى."
            if hasattr(update, 'callback_query') and update.callback_query:
                await update.callback_query.message.edit_text(error_msg)
            else:
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=error_msg
                )
        except Exception as inner_e:
            logger.error(f"Failed to send error message: {inner_e}")

        return False


async def send_long_message(update: Update, context: ContextTypes.DEFAULT_TYPE,
                            long_text: str, reply_markup=None, parse_mode="HTML",
                            chunk_size: int = 4000) -> bool:
    """
    إرسال رسالة طويلة بتقطيعها إلى أجزاء
    """
    try:
        # تنظيف النص
        safe_text = sanitize_telegram_text(long_text, chunk_size * 10)  # حد أعلى

        # تقطيع النص إلى أجزاء
        chunks = []
        for i in range(0, len(safe_text), chunk_size):
            chunk = safe_text[i:i + chunk_size]
            chunks.append(chunk)

        # إرسال الأجزاء
        for i, chunk in enumerate(chunks):
            if i == 0 and reply_markup:
                # إضافة الأزرار للجزء الأول فقط
                await send_message(update, context, chunk, reply_markup, parse_mode)
            else:
                await send_message(update, context, chunk, None, parse_mode)

        return True

    except Exception as e:
        logger.error(f"Error in send_long_message: {e}")
        return False


def get_message_object(update: Update):
    """
    الحصول على كائن الرسالة من التحديث
    """
    if hasattr(update, "message") and update.message:
        return update.message
    elif hasattr(update, "callback_query") and update.callback_query and update.callback_query.message:
        return update.callback_query.message
    return None