# 📂 utils.py - الإصدار المحسن
import logging
import asyncio
from datetime import datetime, timedelta
import config
from db_manager import list_force_channels
from telegram import InlineKeyboardMarkup, InlineKeyboardButton, Update
from telegram.ext import ContextTypes

# إعداد اللوجر
logger = logging.getLogger(__name__)

# تخزين مؤقت للتحقق من الاشتراك (لتقليل استعلامات API)
_subscription_cache = {}
_CACHE_DURATION = 300  # 5 دقائق


async def is_user_subscribed_to_all(context: ContextTypes.DEFAULT_TYPE, user_id: int):
    """
    التحقق من أن المستخدم مشترك في جميع القنوات الإلزامية.
    يرجع (True, []) إذا كان مشترك، أو (False, [القنوات الناقصة]).
    يستخدم التخزين المؤقت لتقليل استعلامات API.
    """
    # التحقق من التخزين المؤقت أولاً
    cache_key = f"{user_id}"
    current_time = datetime.now()

    if cache_key in _subscription_cache:
        cached_data = _subscription_cache[cache_key]
        if current_time - cached_data['timestamp'] < timedelta(seconds=_CACHE_DURATION):
            return cached_data['result']

    missing_channels = []
    channels = list_force_channels()

    for identifier, title in channels:
        try:
            # محاولة الحصول على معلومات العضو
            member = await context.bot.get_chat_member(chat_id=identifier, user_id=user_id)
            if member.status in ["left", "kicked"]:
                missing_channels.append((identifier, title))
        except Exception as e:
            # إذا القناة غير موجودة أو البوت ليس أدمن
            logger.warning(f"Error checking channel {identifier}: {e}")
            missing_channels.append((identifier, title or identifier))

    result = (len(missing_channels) == 0, missing_channels)

    # تخزين النتيجة في الذاكرة المؤقتة
    _subscription_cache[cache_key] = {
        'result': result,
        'timestamp': current_time
    }

    return result


async def force_subscription_message(update: Update, context: ContextTypes.DEFAULT_TYPE, missing_channels):
    """إرسال رسالة للمستخدم بضرورة الاشتراك في القنوات."""
    try:
        text = "🚨 يجب عليك الاشتراك في القنوات التالية أولاً:\n\n"
        kb = []

        for identifier, title in missing_channels:
            btn_text = title or identifier
            display_text = f"📢 {btn_text}"

            # محاولة إنشاء رابط مناسب
            link = None
            try:
                if identifier.startswith("@"):
                    link = f"https://t.me/{identifier[1:]}"
                elif identifier.startswith("-100"):
                    # للحصول على رابط القناة الخاصة
                    chat = await context.bot.get_chat(identifier)
                    if hasattr(chat, 'username') and chat.username:
                        link = f"https://t.me/{chat.username}"
                    elif hasattr(chat, 'invite_link') and chat.invite_link:
                        link = chat.invite_link
                    else:
                        # إذا لم يكن هناك رابط، نعرض المعرف فقط
                        display_text = f"📢 {btn_text} (ID: {identifier})"
            except Exception as e:
                logger.warning(f"Failed to get chat info for {identifier}: {e}")
                display_text = f"📢 {btn_text} (ID: {identifier})"

            if link:
                kb.append([InlineKeyboardButton(display_text, url=link)])
            else:
                text += f"• {display_text}\n"

        kb.append([InlineKeyboardButton("✅ تحققت من الاشتراك", callback_data="check_subscription")])
        kb.append([InlineKeyboardButton("📞 تواصل مع المطور", url=f"https://t.me/{config.DEVELOPER_TG.lstrip('@')}")])

        if hasattr(update, "callback_query") and update.callback_query:
            await update.callback_query.message.reply_text(text, reply_markup=InlineKeyboardMarkup(kb))
        else:
            await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(kb))

    except Exception as e:
        logger.error(f"Error in force_subscription_message: {e}")
        # محاولة إرسال رسالة بديلة
        try:
            error_msg = "❌ حدث خطأ في تحميل قنوات الاشتراك. يرجى المحاولة لاحقاً."
            if hasattr(update, "callback_query") and update.callback_query:
                await update.callback_query.message.reply_text(error_msg)
            else:
                await update.message.reply_text(error_msg)
        except Exception as inner_e:
            logger.error(f"Failed to send error message: {inner_e}")


def need_subscribe_kb():
    """كي بورد فيه زر للتحقق من الاشتراك"""
    kb = [
        [InlineKeyboardButton("✅ تحققت من الاشتراك", callback_data="check_subscription")],
        [InlineKeyboardButton("📞 تواصل مع المطور", url=f"https://t.me/{config.DEVELOPER_TG.lstrip('@')}")]
    ]
    return InlineKeyboardMarkup(kb)


# ---------------- إشعارات إحصائية ----------------
async def notify_stats(context: ContextTypes.DEFAULT_TYPE, message: str):
    """
    إرسال إشعار إلى قناة الإحصاءات (إذا موجودة في config).
    """
    if not config.STATS_CHANNEL:
        return
    try:
        await context.bot.send_message(chat_id=config.STATS_CHANNEL, text=message)
    except Exception as e:
        logger.error(f"Error sending stats notification: {e}")


# ---------------- مسح التخزين المؤقت ----------------
def clear_subscription_cache():
    """مسح التخزين المؤقت للاشتراكات"""
    global _subscription_cache
    _subscription_cache = {}
    logger.info("Subscription cache cleared")


# ---------------- دوال مساعدة إضافية ----------------
async def check_user_subscription(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """
    دالة مختصرة للتحقق من الاشتراك (للتوافق مع الكود القديم)
    """
    try:
        is_subscribed, _ = await is_user_subscribed_to_all(context, user_id)
        return is_subscribed
    except Exception as e:
        logger.error(f"Error in check_user_subscription: {e}")
        return False


async def send_subscription_required_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    إرسال رسالة الاشتراك الإلزامي للمستخدم
    """
    try:
        channels = list_force_channels()
        if not channels:
            return True

        # التحقق من الاشتراك
        user_id = update.effective_user.id
        is_subscribed, missing_channels = await is_user_subscribed_to_all(context, user_id)

        if not is_subscribed:
            await force_subscription_message(update, context, missing_channels)
            return False

        return True
    except Exception as e:
        logger.error(f"Error in send_subscription_required_message: {e}")
        return False