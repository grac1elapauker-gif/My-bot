import asyncio
import logging
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

import config
from db_manager import (
    add_section, add_subject, update_section, update_subject,
    delete_section, delete_subject, delete_file, get_section_info,
    get_subject_info, get_file_by_id, get_children, get_sections,
    get_files_by_subject, create_backup, list_backups, restore_backup,
    list_force_channels, add_force_channel, remove_force_channel,
    list_publishers, add_publisher, remove_publisher,
    get_stats, get_all_users, ban_user, update_user_state, get_user_state,
    delete_user_state, copy_file_to_category,
    extract_user_id_from_input, extract_channel_info_from_input, get_user_info,
    add_file_record
)
from keyboards import (
    admin_main_kb, back_to_admin_kb, confirm_kb, admin_sections_root_kb,
    admin_subjects_kb, admin_files_kb, admin_manage_channels_kb,
    admin_remove_channel_kb, admin_manage_publishers_kb,
    admin_publishers_list_kb, edit_file_kb, broadcast_confirm_kb,
    edit_about_confirm_kb, choose_subject_kb
)
from utils_messages import send_message, check_subscription, read_about_text, write_about_text
from handlers_user import show_section_content, show_subject_files, send_file_to_user
from utils import force_subscription_message

logger = logging.getLogger(__name__)

user_states = {}

def get_user_state_db(user_id: int) -> dict:
    try:
        state_data = get_user_state(user_id)
        return state_data if state_data else {}
    except Exception as e:
        logger.error(f"Error getting user state from DB: {e}")
        return {}

def set_user_state_db(user_id: int, state: dict):
    try:
        update_user_state(user_id, state)
        user_states[user_id] = state
    except Exception as e:
        logger.error(f"Error setting user state in DB: {e}")

def delete_user_state_db(user_id: int):
    try:
        delete_user_state(user_id)
        user_states.pop(user_id, None)
    except Exception as e:
        logger.error(f"Error deleting user state from DB: {e}")

async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        if user_id in config.ADMIN_IDS:
            await send_message(update, context, "🛠 لوحة إدارة الأدمن:", reply_markup=admin_main_kb())
        else:
            await send_message(update, context, "❌ ليس لديك صلاحية للوصول إلى لوحة الإدارة")
    except Exception as e:
        logger.error(f"Error in admin_cmd: {e}")

async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        stats = get_stats()
        stats_text = f"""
📊 <b>إحصائيات البوت</b>

👥 <b>إجمالي المستخدمين:</b> {stats['total_users']}
👤 <b>نشطين اليوم:</b> {stats['active_today']}
📚 <b>إجمالي الملفات:</b> {stats['total_files']}
📥 <b>إجمالي التنزيلات:</b> {stats['total_downloads']}
📁 <b>الأقسام:</b> {stats['total_sections']}
📖 <b>المواد:</b> {stats['total_subjects']}

⭐ <b>أفضل الملفات:</b>
""" + "\n".join([f"• {file['title']} ({file['downloads']} 📥)" for file in stats.get('top_files', [])[:3]]) + """

🏆 <b>أكثر الأقسام نشاطاً:</b>
""" + "\n".join(
            [f"• {section['name']} ({section['file_count']} ملف)" for section in stats.get('active_sections', [])[:3]])

        await send_message(update, context, stats_text, parse_mode="HTML", reply_markup=admin_main_kb())
    except Exception as e:
        logger.error(f"Error in stats_cmd: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء تحميل الإحصائيات.", reply_markup=admin_main_kb())

async def show_admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await send_message(update, context, "🛠 لوحة إدارة الأدمن:", reply_markup=admin_main_kb())
    except Exception as e:
        logger.error(f"Error in show_admin_panel: {e}")

async def admin_manage_sections(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        text = "🛠 إدارة الأقسام والمواد:\n\nاختر الإجراء المطلوب:"
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📂 إضافة قسم", callback_data="admin_add_section")],
            [InlineKeyboardButton("📖 إضافة مادة", callback_data="admin_add_subject_menu")],
            [InlineKeyboardButton("📋 عرض الأقسام", callback_data="admin_view_sections")],
            [InlineKeyboardButton("◀️ رجوع", callback_data="admin_panel")]
        ])
        await send_message(update, context, text, reply_markup=kb)
    except Exception as e:
        logger.error(f"Error in admin_manage_sections: {e}")

async def handle_confirm_delete(update: Update, context: ContextTypes.DEFAULT_TYPE, item_type: str, item_id: int):
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
        success = False
        message = ""
        if item_type == "section":
            success = delete_section(item_id)
            message = "✅ تم حذف القسم وجميع محتوياته!" if success else "❌ فشل في حذف القسم."
        elif item_type == "subject":
            success = delete_subject(item_id)
            message = "✅ تم حذف المادة وجميع ملفاتها!" if success else "❌ فشل في حذف المادة."
        elif item_type == "file":
            success = delete_file(item_id)
            message = "✅ تم حذف الملف!" if success else "❌ فشل في حذف الملف."
        else:
            message = "❌ نوع العنصر غير معروف."
        await send_message(update, context, message, reply_markup=admin_main_kb())
    except Exception as e:
        logger.error(f"Error in handle_confirm_delete: {e}")
        await send_message(update, context, f"❌ حدث خطأ أثناء الحذف: {e}", reply_markup=admin_main_kb())

async def upload_file_state(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        set_user_state_db(user_id, {'state': 'waiting_for_file'})
        await send_message(update, context, "📤 أرسل الملف الذي تريد رفعه:")
    except Exception as e:
        logger.error(f"Error in upload_file_state: {e}")

async def manage_backups(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        backups = list_backups()
        text = "💾 إدارة النسخ الاحتياطية:\n\n"
        kb = InlineKeyboardMarkup([])
        kb.inline_keyboard.append([InlineKeyboardButton("🔄 إنشاء نسخة جديدة", callback_data="create_backup")])
        if backups:
            text += "النسخ المتاحة:\n"
            for backup in backups[:5]:
                size_mb = backup['size'] / (1024 * 1024)
                text += f"• {backup['filename']} ({size_mb:.2f} MB)\n"
            for backup in backups[:3]:
                kb.inline_keyboard.append([InlineKeyboardButton(
                    f"⏪ استعادة {backup['filename'][:15]}...",
                    callback_data=f"restore_backup_{backup['filename']}"
                )])
        else:
            text += "لا توجد نسخ احتياطية حالياً.\n"
        kb.inline_keyboard.append([InlineKeyboardButton("◀️ رجوع", callback_data="admin_panel")])
        await send_message(update, context, text, reply_markup=kb)
    except Exception as e:
        logger.error(f"Error in manage_backups: {e}")

async def manage_channels(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        channels = list_force_channels()
        text = "📣 قنوات الاشتراك الإجباري:\n\n"
        if channels:
            for i, (identifier, title) in enumerate(channels, 1):
                text += f"{i}. {title or identifier}\n"
        else:
            text += "لا توجد قنوات إلزامية حالياً.\n"
        text += "\nاختر الإجراء:"
        kb = admin_manage_channels_kb()
        await send_message(update, context, text, reply_markup=kb)
    except Exception as e:
        logger.error(f"Error in manage_channels: {e}")

async def admin_broadcast_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
        set_user_state_db(user_id, {'state': 'waiting_for_broadcast_message'})
        await send_message(update, context, "📢 أرسل الرسالة التي تريد إرسالها لجميع المستخدمين:")
    except Exception as e:
        logger.error(f"Error in admin_broadcast_handler: {e}")

async def execute_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
        state = get_user_state_db(user_id)
        broadcast_message = state.get('broadcast_message', '')
        if not broadcast_message:
            await send_message(update, context, "❌ لم يتم العثور على رسالة البث.")
            return
        users = get_all_users()
        total_users = len(users)
        success_count = 0
        fail_count = 0
        failed_users = []
        await send_message(update, context, f"📤 جاري إرسال الرسالة لـ {total_users} مستخدم...")
        batch_size = 30
        delay_between_batches = 1.0
        for i in range(0, total_users, batch_size):
            batch = users[i:i + batch_size]
            for user_id in batch:
                try:
                    await context.bot.send_message(
                        chat_id=user_id,
                        text=f"📢 إشعار من الإدارة:\n\n{broadcast_message}"
                    )
                    success_count += 1
                except Exception as e:
                    fail_count += 1
                    failed_users.append(user_id)
                    logger.warning(f"Failed to send to user {user_id}: {e}")
            if i + batch_size < total_users:
                await asyncio.sleep(delay_between_batches)
        retry_success = 0
        if failed_users:
            await send_message(update, context, f"🔄 جاري إعادة المحاولة لـ {len(failed_users)} مستخدم...")
            for user_id in failed_users:
                try:
                    await context.bot.send_message(
                        chat_id=user_id,
                        text=f"📢 إشعار من الإدارة:\n\n{broadcast_message}"
                    )
                    success_count += 1
                    retry_success += 1
                    await asyncio.sleep(0.1)
                except Exception:
                    pass
        result_text = f"""
✅ تم الانتهاء من البث الجماعي:

✅ تم بنجاح: {success_count}
❌ فشل: {max(0, fail_count - retry_success)}
🔄 نجح في المحاولة الثانية: {retry_success}
📊 الإجمالي: {total_users}
        """.strip()
        await send_message(update, context, result_text, reply_markup=admin_main_kb())
        delete_user_state_db(user_id)
    except Exception as e:
        logger.error(f"Error in execute_broadcast: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء البث الجماعي.", reply_markup=admin_main_kb())

async def manage_publishers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        publishers = list_publishers()
        text = "👥 إدارة المشرفين:\n\n"
        if publishers:
            for i, publisher in enumerate(publishers, 1):
                text += f"{i}. {publisher.get('username', publisher['user_id'])} ({publisher['user_id']})\n"
        else:
            text += "لا يوجد مشرفين حالياً.\n"
        kb = admin_manage_publishers_kb()
        await send_message(update, context, text, reply_markup=kb)
    except Exception as e:
        logger.error(f"Error in manage_publishers: {e}")

async def handle_remove_publisher(update: Update, context: ContextTypes.DEFAULT_TYPE, publisher_id: int):
    try:
        if remove_publisher(publisher_id):
            await send_message(update, context, f"✅ تم حذف المشرف {publisher_id}.", reply_markup=admin_main_kb())
        else:
            await send_message(update, context, "❌ فشل في حذف المشرف.", reply_markup=admin_main_kb())
    except Exception as e:
        logger.error(f"Error in handle_remove_publisher: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء حذف المشرف.", reply_markup=admin_main_kb())

async def admin_edit_about_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
        set_user_state_db(user_id, {'state': 'waiting_for_about_text'})
        current_about = read_about_text()
        text = f"""
📝 تعديل نص 'عن البوت':

<b>النص الحالي:</b>
{current_about[:500]}{'...' if len(current_about) > 500 else ''}

<b>أرسل النص الجديد (الحد الأقصى: 2000 حرف):</b>
        """.strip()
        await send_message(update, context, text, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Error in admin_edit_about_handler: {e}")

async def execute_edit_about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
        state = get_user_state_db(user_id)
        new_about = state.get('about_text', '')
        if not new_about:
            await send_message(update, context, "❌ لم يتم العثور على النص الجديد.")
            return
        if len(new_about) > 2000:
            new_about = new_about[:2000]
            await send_message(update, context, "⚠️ تم تقطيع النص إلى 2000 حرف.")
        if write_about_text(new_about):
            await send_message(update, context, "✅ تم تحديث نص 'عن البوت' بنجاح!", reply_markup=admin_main_kb())
        else:
            await send_message(update, context, "❌ فشل في تحديث النص.", reply_markup=admin_main_kb())
        delete_user_state_db(user_id)
    except Exception as e:
        logger.error(f"Error in execute_edit_about: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء التعديل.", reply_markup=admin_main_kb())

# ----------- نسخ الملفات للأدمن ----------- #
async def admin_copy_file_handler(update: Update, context: ContextTypes.DEFAULT_TYPE, file_id: int):
    """
    عند الضغط على زر "📑 نسخ ملف"
    """
    try:
        user_id = update.effective_user.id
        set_user_state_db(user_id, {"state": "choosing_subject_for_copy", "file_id": file_id})

        await send_message(update, context, "📂 اختر المادة التي تريد نسخ الملف إليها:", reply_markup=choose_subject_kb())
    except Exception as e:
        logger.error(f"Error in admin_copy_file_handler: {e}")

async def admin_confirm_copy_file_handler(update: Update, context: ContextTypes.DEFAULT_TYPE, subject_id: int):
    """
    عند اختيار المادة من لوحة choose_subject_kb -> تظهر رسالة تأكيد قبل تنفيذ النسخ
    """
    try:
        user_id = update.effective_user.id
        state = get_user_state_db(user_id)

        if state.get("state") != "choosing_subject_for_copy":
            await send_message(update, context, "❌ لم يتم العثور على عملية نسخ نشطة.")
            return

        file_id = state.get("file_id")
        subject_info = get_subject_info(subject_id)
        if not file_id or not subject_info:
            await send_message(update, context, "❌ لم يتم العثور على الملف أو المادة.")
            return

        # حفظ خطوة التأكيد
        set_user_state_db(user_id, {
            "state": "confirming_copy_file",
            "file_id": file_id,
            "subject_id": subject_id
        })

        file_info = get_file_by_id(file_id)
        file_title = file_info['title'] if file_info else f"ID {file_id}"
        subject_name = subject_info['name']

        text = f"هل تريد نسخ الملف <b>{file_title}</b> إلى المادة <b>{subject_name}</b>؟"
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ تأكيد النسخ", callback_data=f"do_copy_file")],
            [InlineKeyboardButton("❌ إلغاء", callback_data="cancel")]
        ])
        await send_message(update, context, text, parse_mode="HTML", reply_markup=kb)

    except Exception as e:
        logger.error(f"Error in admin_confirm_copy_file_handler: {e}")

async def admin_do_copy_file_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    عند الضغط على زر "تأكيد النسخ"
    """
    try:
        user_id = update.effective_user.id
        state = get_user_state_db(user_id)
        if state.get("state") != "confirming_copy_file":
            await send_message(update, context, "❌ لا توجد عملية نسخ نشطة.")
            return

        file_id = state.get("file_id")
        subject_id = state.get("subject_id")
        subject_info = get_subject_info(subject_id)

        success = copy_file_to_category(file_id, subject_id)
        if success and subject_info:
            subject_name = subject_info['name']
            await send_message(update, context, f"✅ تم نسخ الملف بنجاح إلى مادة: <b>{subject_name}</b>", parse_mode="HTML", reply_markup=admin_main_kb())
        else:
            await send_message(update, context, "❌ فشل نسخ الملف.", reply_markup=admin_main_kb())

        delete_user_state_db(user_id)
    except Exception as e:
        logger.error(f"Error in admin_do_copy_file_handler: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء نسخ الملف.", reply_markup=admin_main_kb())

async def cancel_operation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    هاندلر زر الإلغاء لأي عملية أدمن (نسخ أو غيرها)
    """
    try:
        user_id = update.effective_user.id
        delete_user_state_db(user_id)
        await send_message(update, context, "🚫 تم إلغاء العملية.", reply_markup=admin_main_kb())
    except Exception as e:
        logger.error(f"Error in cancel_operation: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء الإلغاء.", reply_markup=admin_main_kb())

# ----------- معالجات الإضافة الجديدة ----------- #
async def handle_add_publisher(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """بدء عملية إضافة مشرف"""
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
            
        set_user_state_db(user_id, {'state': 'waiting_for_publisher'})
        help_text = """
👤 <b>إضافة مشرف جديد</b>

يمكنك الإضافة بواسطة:
• <b>المعرف الرقمي</b>: 123456789
• <b>اليوزرنيم</b>: @username
• <b>الرابط</b>: https://t.me/username

أرسل الآن المعرف أو اليوزرنيم أو الرابط:
        """.strip()
        
        await send_message(update, context, help_text, parse_mode="HTML")
        
    except Exception as e:
        logger.error(f"Error in handle_add_publisher: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء إعداد إضافة المشرف.")

async def process_add_publisher(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة إدخال المستخدم لإضافة مشرف"""
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
            
        input_text = update.message.text.strip()
        
        target_user_id = extract_user_id_from_input(input_text)
        
        if not target_user_id:
            await send_message(update, context, 
                "❌ لم يتم العثور على المستخدم. تأكد من:\n"
                "• المعرف الرقمي صحيح\n"
                "• اليوزرنيم موجود\n"
                "• الرابط صحيح\n\n"
                "حاول مرة أخرى أو أرسل /cancel للإلغاء"
            )
            return
        
        if add_publisher(target_user_id, user_id):
            user_info = get_user_info(target_user_id)
            user_name = f"@{user_info['username']}" if user_info and user_info.get('username') else f"المستخدم {target_user_id}"
            
            await send_message(update, context, 
                f"✅ <b>تم إضافة المشرف بنجاح!</b>\n\n"
                f"👤 <b>المشرف:</b> {user_name}\n"
                f"🆔 <b>المعرف:</b> {target_user_id}\n"
                f"📅 <b>وقت الإضافة:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                parse_mode="HTML",
                reply_markup=admin_main_kb()
            )
            
            try:
                await context.bot.send_message(
                    chat_id=target_user_id,
                    text="🎉 مبروك! لقد تم ترقيتك إلى مشرف في البوت.\nيمكنك الآن رفع الملفات وإدارة المحتوى."
                )
            except Exception as e:
                logger.warning(f"Failed to send publisher notification to {target_user_id}: {e}")
        
        else:
            await send_message(update, context, 
                "❌ <b>فشل في إضافة المشرف</b>\n\n"
                "قد يكون السبب:\n"
                "• المستخدم مضاف مسبقاً\n"
                "• المستخدم غير موجود في سجلات البوت\n"
                "• خطأ في النظام",
                parse_mode="HTML",
                reply_markup=admin_main_kb()
            )
        
        delete_user_state_db(user_id)
        
    except Exception as e:
        logger.error(f"Error in process_add_publisher: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء إضافة المشرف.", reply_markup=admin_main_kb())
        delete_user_state_db(user_id)

async def handle_add_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """بدء عملية إضافة قناة"""
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
            
        set_user_state_db(user_id, {'state': 'waiting_for_channel'})
        help_text = """
📣 <b>إضافة قناة إجبارية</b>

يمكنك الإضافة بواسطة:
• <b>اليوزرنيم</b>: @channel_username
• <b>معرف القناة</b>: -100123456789
• <b>الرابط</b>: https://t.me/channel_username

أرسل الآن اليوزرنيم أو المعرف أو الرابط:
        """.strip()
        
        await send_message(update, context, help_text, parse_mode="HTML")
        
    except Exception as e:
        logger.error(f"Error in handle_add_channel: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء إعداد إضافة القناة.")

async def process_add_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة إدخال المستخدم لإضافة قناة"""
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
            
        input_text = update.message.text.strip()
        
        channel_identifier, channel_title = extract_channel_info_from_input(input_text)
        
        if not channel_identifier:
            await send_message(update, context, 
                "❌ صيغة غير صحيحة. استخدم:\n"
                "• @channel_username\n"
                "• -100123456789\n"
                "• https://t.me/channel_username\n\n"
                "حاول مرة أخرى أو أرسل /cancel للإلغاء"
            )
            return
        
        add_force_channel(channel_identifier, channel_title)
        
        await send_message(update, context, 
            f"✅ <b>تم إضافة القناة بنجاح!</b>\n\n"
            f"📣 <b>القناة:</b> {channel_title}\n"
            f"🆔 <b>المعرف:</b> {channel_identifier}\n"
            f"📅 <b>وقت الإضافة:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
            f"⚠️ <b>تأكد من:</b>\n"
            f"• البوت مضاف في القناة\n"
            f"• البوت لديه صلاحية إدارة الأعضاء\n"
            f"• القناة عامة أو البوت أدمن فيها",
            parse_mode="HTML",
            reply_markup=admin_main_kb()
        )
        
        delete_user_state_db(user_id)
        
    except Exception as e:
        logger.error(f"Error in process_add_channel: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء إضافة القناة.", reply_markup=admin_main_kb())
        delete_user_state_db(user_id)

# ----------- معالجات الإضافة والتعديل للأقسام والمواد ----------- #
async def process_add_section(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة إضافة قسم جديد"""
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
            
        section_name = update.message.text.strip()
        if not section_name:
            await send_message(update, context, "❌ اسم القسم لا يمكن أن يكون فارغاً.")
            return
            
        if add_section(section_name):
            await send_message(update, context, f"✅ تم إضافة القسم '{section_name}' بنجاح!", reply_markup=admin_main_kb())
        else:
            await send_message(update, context, "❌ فشل في إضافة القسم. قد يكون الاسم مكرراً.", reply_markup=admin_main_kb())
        
        delete_user_state_db(user_id)
        
    except Exception as e:
        logger.error(f"Error in process_add_section: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء إضافة القسم.", reply_markup=admin_main_kb())
        delete_user_state_db(user_id)

async def process_edit_section(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة تعديل قسم"""
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
            
        state = get_user_state_db(user_id)
        section_id = state.get('section_id')
        new_name = update.message.text.strip()
        
        if not new_name:
            await send_message(update, context, "❌ اسم القسم لا يمكن أن يكون فارغاً.")
            return
            
        if update_section(section_id, new_name):
            await send_message(update, context, f"✅ تم تعديل القسم إلى '{new_name}' بنجاح!", reply_markup=admin_main_kb())
        else:
            await send_message(update, context, "❌ فشل في تعديل القسم.", reply_markup=admin_main_kb())
        
        delete_user_state_db(user_id)
        
    except Exception as e:
        logger.error(f"Error in process_edit_section: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء تعديل القسم.", reply_markup=admin_main_kb())
        delete_user_state_db(user_id)

async def process_add_subject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة إضافة مادة جديدة"""
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
            
        state = get_user_state_db(user_id)
        section_id = state.get('section_id')
        subject_name = update.message.text.strip()
        
        if not subject_name:
            await send_message(update, context, "❌ اسم المادة لا يمكن أن يكون فارغاً.")
            return
            
        if add_subject(subject_name, section_id):
            await send_message(update, context, f"✅ تم إضافة المادة '{subject_name}' بنجاح!", reply_markup=admin_main_kb())
        else:
            await send_message(update, context, "❌ فشل في إضافة المادة. قد يكون الاسم مكرراً.", reply_markup=admin_main_kb())
        
        delete_user_state_db(user_id)
        
    except Exception as e:
        logger.error(f"Error in process_add_subject: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء إضافة المادة.", reply_markup=admin_main_kb())
        delete_user_state_db(user_id)

async def process_edit_subject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة تعديل مادة"""
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
            
        state = get_user_state_db(user_id)
        subject_id = state.get('subject_id')
        new_name = update.message.text.strip()
        
        if not new_name:
            await send_message(update, context, "❌ اسم المادة لا يمكن أن يكون فارغاً.")
            return
            
        if update_subject(subject_id, new_name):
            await send_message(update, context, f"✅ تم تعديل المادة إلى '{new_name}' بنجاح!", reply_markup=admin_main_kb())
        else:
            await send_message(update, context, "❌ فشل في تعديل المادة.", reply_markup=admin_main_kb())
        
        delete_user_state_db(user_id)
        
    except Exception as e:
        logger.error(f"Error in process_edit_subject: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء تعديل المادة.", reply_markup=admin_main_kb())
        delete_user_state_db(user_id)

# =========== الدوال الجديدة لمعالجة رفع الملفات ===========

async def process_subject_selection_for_upload(update: Update, context: ContextTypes.DEFAULT_TYPE, subject_id: int):
    """
    يتم استدعاؤها بعد اختيار المادة. تحفظ المادة المختارة وتطلب إرسال الملف.
    """
    try:
        user_id = update.effective_user.id
        subject_info = get_subject_info(subject_id)
        if not subject_info:
            await send_message(update, context, "❌ المادة غير موجودة. يرجى المحاولة مرة أخرى.")
            return

        set_user_state_db(user_id, {
            'state': 'waiting_for_file_upload',
            'subject_id': subject_id,
            'subject_name': subject_info['name']
        })

        text = f"""
✅ تم اختيار المادة: <b>{subject_info['name']}</b>

الخطوة 2: الآن، أرسل الملف (أو مجموعة ملفات) الذي تريد رفعه في هذه المادة.

📝 سيتم استخدام اسم الملف كعنوان تلقائي.
        """.strip()
        await send_message(update, context, text, parse_mode="HTML")

    except Exception as e:
        logger.error(f"Error processing subject selection for upload: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء اختيار المادة.")


async def process_file_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    الدالة النهائية التي تعالج الملف بعد إرساله من قبل الأدمن.
    """
    try:
        user_id = update.effective_user.id
        state = get_user_state_db(user_id)

        if not state or state.get('state') != 'waiting_for_file_upload':
            await send_message(update, context, "يرجى اختيار المادة أولاً لبدء عملية الرفع.")
            return
        
        if not update.message.document:
            await send_message(update, context, "❌ لم يتم العثور على ملف في الرسالة.")
            return

        doc = update.message.document
        subject_id = state.get('subject_id')
        subject_name = state.get('subject_name', 'غير معروف')

        title = doc.file_name or f"ملف بتاريخ {datetime.now().strftime('%Y-%m-%d')}"
        
        file_id = add_file_record(
            subject_id=subject_id,
            title=title,
            description="",
            tg_file_id=doc.file_id,
            file_name=doc.file_name,
            file_type='نظري',
            semester='غير محدد',
            storage_message_id=update.message.message_id,
            uploaded_by=user_id
        )

        if file_id:
            await send_message(update, context, 
                f"✅ تم رفع الملف '<b>{title}</b>' بنجاح إلى مادة '<b>{subject_name}</b>'.\n\n"
                f"🆔 رقم الملف: {file_id}\n"
                "📤 يمكنك إرسال ملف آخر لنفس المادة أو استخدام /admin للعودة للوحة التحكم."
            , parse_mode="HTML")
        else:
            await send_message(update, context, "❌ حدث خطأ أثناء حفظ الملف في قاعدة البيانات.")

    except Exception as e:
        logger.error(f"Error in process_file_upload: {e}")
        await send_message(update, context, "❌ حدث خطأ فادح أثناء معالجة الملف.")

async def handle_cancel_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    إلغاء عملية رفع الملف الحالية
    """
    try:
        user_id = update.effective_user.id
        delete_user_state_db(user_id)
        await send_message(update, context, "🚫 تم إلغاء عملية رفع الملف.", reply_markup=admin_main_kb())
    except Exception as e:
        logger.error(f"Error in handle_cancel_upload: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء الإلغاء.")