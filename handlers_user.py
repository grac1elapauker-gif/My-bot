# 📂 handlers_user.py - الإصدار الكامل
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

import config
from db_manager import (
    update_user_log, get_user_info, list_force_channels,
    get_sections, get_section_info, get_subject_info,
    get_files_by_subject, get_file_by_id, increment_downloads,
    update_user_download
)
from keyboards import student_main_kb, sections_kb, file_actions_kb
from utils_messages import send_message, check_subscription, read_about_text, send_long_message
from utils import force_subscription_message

# إعداد اللوجر
logger = logging.getLogger(__name__)


# =========== أوامر المستخدم ===========
async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user = update.effective_user
        update_user_log(user.id, user.username or "", user.first_name or "")
        user_info = get_user_info(user.id)

        # التحقق من الحظر
        if user_info and user_info.get('is_banned', 0) == 1:
            await send_message(update, context, "❌ تم حظرك من استخدام البوت.")
            return

        # التحقق من الاشتراك
        if not await check_subscription(user.id, context):
            await force_subscription_message(update, context, list_force_channels())
            return

        about = read_about_text()
        welcome_text = f"""
مرحباً بك يا {user.first_name} 👋

{about}
        """.strip()

        if user.id in config.ADMIN_IDS:
            from keyboards import admin_main_kb
            await send_message(update, context, welcome_text, reply_markup=admin_main_kb())
        else:
            await send_message(update, context, welcome_text, reply_markup=student_main_kb())

    except Exception as e:
        logger.error(f"Error in start_cmd: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء تحميل البيانات. يرجى المحاولة لاحقاً.")


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        help_text = f"""
<b>📚 بوت المحتوى التعليمي</b>

<b>الأوامر المتاحة:</b>
/start - بدء استخدام البوت
/help - عرض هذه الرسالة
/search - البحث عن الملفات
/categories - تصفح الأقسام
/download - تحميل ملف

<b>للأدمن فقط:</b>
/admin - لوحة التحكم
/stats - الإحصائيات

📞 للمساعدة: {config.DEVELOPER_TG}
        """
        await send_message(update, context, help_text, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Error in help_cmd: {e}")


# =========== واجهة المستخدم ===========
async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await send_message(update, context, "🏠 الرئيسية", reply_markup=student_main_kb())
    except Exception as e:
        logger.error(f"Error in show_main_menu: {e}")


async def browse_sections(update: Update, context: ContextTypes.DEFAULT_TYPE, parent_id=None):
    try:
        sections = get_sections(parent_id)

        if parent_id:
            section_info = get_section_info(parent_id)
            if section_info:
                text = f"📂 الأقسام في {section_info['name']}:"
            else:
                text = "📚 الأقسام المتاحة:"
        else:
            text = "📚 الأقسام الرئيسية:"

        if not sections:
            text += "\n\n📭 لا توجد أقسام متاحة حالياً."
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔄 تحديث", callback_data="browse_sections_root")]])
        else:
            text += "\n\nاختر قسمًا لتصفح محتوياته:"
            kb = sections_kb(parent_id, True, False)

        await send_message(update, context, text, reply_markup=kb)

    except Exception as e:
        logger.error(f"Error in browse_sections: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء تحميل الأقسام.")


async def show_subject_files(update: Update, context: ContextTypes.DEFAULT_TYPE, subject_id: int):
    try:
        files = get_files_by_subject(subject_id)
        subject_info = get_subject_info(subject_id)

        if not subject_info:
            await send_message(update, context, "❌ المادة غير موجودة.")
            return

        text = f"📖 {subject_info['name']}\n\n"

        if not files:
            text += "📭 لا توجد ملفات في هذه المادة حالياً.\n\n"
            text += "👉 يمكنك التواصل مع المطور لإضافة المحتوى."
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("◀️ رجوع", callback_data=f"back_subject_{subject_id}")]])
        else:
            text += f"الملفات المتاحة ({len(files)}):"
            kb = InlineKeyboardMarkup([])

            for file in files:
                title = file.get('title', f'ملف {file["id"]}')
                downloads = file.get('downloads', 0)
                button_text = f"📄 {title[:25]}{'...' if len(title) > 25 else ''} ({downloads} 📥)"

                kb.inline_keyboard.append([
                    InlineKeyboardButton(button_text, callback_data=f"file_{file['id']}")
                ])

            kb.inline_keyboard.append([InlineKeyboardButton("◀️ رجوع", callback_data=f"back_subject_{subject_id}")])

        await send_message(update, context, text, reply_markup=kb)

    except Exception as e:
        logger.error(f"Error in show_subject_files: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء تحميل الملفات.")


async def show_file_details(update: Update, context: ContextTypes.DEFAULT_TYPE, file_id: int):
    try:
        file_info = get_file_by_id(file_id)
        if not file_info:
            await send_message(update, context, "❌ الملف غير موجود.")
            return

        text = f"""
📄 <b>{file_info['title']}</b>

{file_info['description'] or '📝 لا يوجد وصف متاح'}

📥 <b>مرات التحميل:</b> {file_info['downloads']}
🆔 <b>رقم الملف:</b> {file_info['id']}
        """.strip()

        await send_message(update, context, text, reply_markup=file_actions_kb(file_id), parse_mode="HTML")

    except Exception as e:
        logger.error(f"Error in show_file_details: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء تحميل تفاصيل الملف.")


async def send_file_to_user(update: Update, context: ContextTypes.DEFAULT_TYPE, file_id: int):
    try:
        file_info = get_file_by_id(file_id)
        if not file_info:
            await send_message(update, context, "❌ الملف غير موجود.")
            return

        # زيادة عدد التحميلات
        new_downloads = increment_downloads(file_id)
        update_user_download(update.effective_user.id)

        caption = f"""
📄 <b>{file_info['title']}</b>

{file_info['description'] or '📝 لا يوجد وصف'}

📥 <b>تم التحميل:</b> {new_downloads} مرة
🆔 <b>رقم الملف:</b> {file_id}
        """.strip()

        try:
            await context.bot.send_document(
                chat_id=update.effective_chat.id,
                document=file_info['tg_file_id'],
                caption=caption,
                parse_mode="HTML"
            )

        except Exception as send_error:
            logger.error(f"Error sending file {file_id}: {send_error}")

            # تحديد نوع الخطأ وإرسال رسالة مناسبة
            error_msg = "❌ حدث خطأ أثناء إرسال الملف."

            if "file is too big" in str(send_error).lower():
                error_msg = "📦 حجم الملف كبير جداً. يرجى التواصل مع المطور."
            elif "file not found" in str(send_error).lower():
                error_msg = "🔍 الملف غير موجود على السيرفر. يرجى التواصل مع المطور."
            elif "wrong file identifier" in str(send_error).lower():
                error_msg = "🆔 رابط الملف غير صالح. يرجى التواصل مع المطور."

            await send_message(update, context, error_msg)

    except Exception as e:
        logger.error(f"Error in send_file_to_user: {e}")
        await send_message(update, context, "❌ حدث خطأ غير متوقع أثناء التحميل.")


# =========== معالجة الرسائل النصية ===========
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة الرسائل النصية من المستخدمين"""
    try:
        user_id = update.effective_user.id
        text = update.message.text.strip()

        logger.info(f"رسالة من {user_id}: {text}")

        # إذا كان النص عبارة عن رقم، قد يكون محاولة تحميل ملف برقم
        if text.isdigit():
            file_id = int(text)
            file_info = get_file_by_id(file_id)
            if file_info:
                await send_file_to_user(update, context, file_id)
                return
            else:
                await send_message(update, context, "❌ لا يوجد ملف بهذا الرقم.")
                return

        # الرد على الرسائل العامة
        responses = {
            "مرحبا": "مرحباً بك! 👋",
            "اهلا": "أهلاً وسهلاً! 😊",
            "شكرا": "العفو! 💙",
            "hello": "Hello! 👋",
            "hi": "Hi there! 😊",
            "السلام عليكم": "وعليكم السلام ورحمة الله 🌸"
        }

        if text.lower() in responses:
            await send_message(update, context, responses[text.lower()])
        else:
            await send_message(update, context, "👋 أهلاً بك! استخدم الأزرار أو الأوامر للتفاعل مع البوت.",
                               reply_markup=student_main_kb())

    except Exception as e:
        logger.error(f"Error in handle_message: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء معالجة الرسالة.")

async def show_section_content(update: Update, context: ContextTypes.DEFAULT_TYPE, section_id: int):
    try:
        await browse_sections(update, context, section_id)
    except Exception as e:
        logger.error(f"Error in show_section_content: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء تحميل محتوى القسم.")

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة الملفات المرسلة"""
    try:
        user_id = update.effective_user.id
        user_info = get_user_info(user_id)

        # التحقق إذا كان المستخدم أدمن أو مشرف
        if user_id not in config.ADMIN_IDS and user_id not in config.PUBLISHER_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية لرفع الملفات.")
            return

        # هنا يمكن إضافة منطق معالجة الملفات للأدمن
        await send_message(update, context, "📁 تم استلام الملف. سيتم معالجته قريباً.")

    except Exception as e:
        logger.error(f"Error in handle_document: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء معالجة الملف.")