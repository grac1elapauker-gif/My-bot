# 📂 handlers_router.py - النسخة الكاملة المصححة
import asyncio
import config
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from db_manager import (
    get_section_info, get_subject_info, get_file_by_id, get_user_info,
    create_backup, restore_backup, list_publishers, remove_force_channel,
    update_section, update_subject, delete_section, delete_subject, delete_file,
    add_section, add_subject, get_sections, get_subjects, get_files_by_subject,
    extract_user_id_from_input, extract_channel_info_from_input
)
from utils_messages import send_message, check_subscription
from keyboards import (
    student_main_kb, admin_main_kb, back_to_admin_kb,
    admin_remove_channel_kb, admin_publishers_list_kb, file_actions_kb, confirm_kb,
    choose_subject_kb, admin_sections_kb, admin_subjects_kb, admin_files_kb,
    admin_add_subject_menu_kb
)
from handlers_user import (
    show_main_menu, browse_sections, show_section_content,
    show_subject_files, show_file_details, send_file_to_user
)
from handlers_admin import (
    show_admin_panel, admin_manage_sections, upload_file_state,
    manage_channels, stats_cmd, manage_backups,
    admin_broadcast_handler, execute_broadcast,
    manage_publishers, admin_edit_about_handler, execute_edit_about,
    handle_confirm_delete, handle_remove_publisher,
    get_user_state_db, set_user_state_db, delete_user_state_db,
    admin_copy_file_handler, admin_confirm_copy_file_handler,
    admin_do_copy_file_handler, cancel_operation,
    handle_add_publisher, process_add_publisher,
    handle_add_channel, process_add_channel,
    process_add_section, process_edit_section,
    process_add_subject, process_edit_subject
)
from utils import force_subscription_message

logger = logging.getLogger(__name__)

# =========== معالجات جديدة للأزرار الإدارية ===========
async def handle_admin_open_section(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """فتح قسم في وضع الإدارة"""
    try:
        section_id = int(data)
        sections = get_sections(section_id)
        text = f"📂 محتويات القسم:"
        
        if not sections:
            text += "\n\n📭 لا توجد أقسام فرعية أو مواد."
        
        await send_message(update, context, text, reply_markup=admin_sections_kb(section_id))
    except Exception as e:
        logger.error(f"Error in handle_admin_open_section: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء فتح القسم.")

async def handle_admin_edit_section(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """بدء تعديل قسم"""
    try:
        section_id = int(data)
        section_info = get_section_info(section_id)
        if not section_info:
            await send_message(update, context, "❌ القسم غير موجود.")
            return
            
        user_id = update.effective_user.id
        set_user_state_db(user_id, {
            'state': 'editing_section',
            'section_id': section_id,
            'current_name': section_info['name']
        })
        
        await send_message(update, context, f"✏️ تعديل القسم:\n\nالاسم الحالي: {section_info['name']}\n\nأرسل الاسم الجديد:")
    except Exception as e:
        logger.error(f"Error in handle_admin_edit_section: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء التعديل.")

async def handle_admin_delete_section(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """طلب حذف قسم"""
    try:
        section_id = int(data)
        section_info = get_section_info(section_id)
        if not section_info:
            await send_message(update, context, "❌ القسم غير موجود.")
            return
            
        await send_message(update, context, 
            f"🗑 <b>حذف القسم</b>\n\n"
            f"📂 القسم: {section_info['name']}\n"
            f"🆔 المعرف: {section_id}\n\n"
            f"⚠️ <b>تحذير:</b> سيتم حذف جميع المحتويات الداخلية أيضاً!\n"
            f"هل تريد المتابعة؟",
            parse_mode="HTML",
            reply_markup=confirm_kb("delete", "section", section_id)
        )
    except Exception as e:
        logger.error(f"Error in handle_admin_delete_section: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء الحذف.")

async def handle_admin_open_subject(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """فتح مادة في وضع الإدارة"""
    try:
        subject_id = int(data)
        subject_info = get_subject_info(subject_id)
        if not subject_info:
            await send_message(update, context, "❌ المادة غير موجودة.")
            return
            
        files = get_files_by_subject(subject_id)
        text = f"📖 المادة: {subject_info['name']}\n\n"
        text += f"📁 عدد الملفات: {len(files)}"
        
        await send_message(update, context, text, reply_markup=admin_files_kb(subject_id))
    except Exception as e:
        logger.error(f"Error in handle_admin_open_subject: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء فتح المادة.")

async def handle_admin_edit_subject(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """بداء تعديل مادة"""
    try:
        subject_id = int(data)
        subject_info = get_subject_info(subject_id)
        if not subject_info:
            await send_message(update, context, "❌ المادة غير موجودة.")
            return
            
        user_id = update.effective_user.id
        set_user_state_db(user_id, {
            'state': 'editing_subject',
            'subject_id': subject_id,
            'current_name': subject_info['name']
        })
        
        await send_message(update, context, f"✏️ تعديل المادة:\n\nالاسم الحالي: {subject_info['name']}\n\nأرسل الاسم الجديد:")
    except Exception as e:
        logger.error(f"Error in handle_admin_edit_subject: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء التعديل.")

async def handle_admin_delete_subject(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """طلب حذف مادة"""
    try:
        subject_id = int(data)
        subject_info = get_subject_info(subject_id)
        if not subject_info:
            await send_message(update, context, "❌ المادة غير موجودة.")
            return
            
        await send_message(update, context, 
            f"🗑 <b>حذف المادة</b>\n\n"
            f"📖 المادة: {subject_info['name']}\n"
            f"🆔 المعرف: {subject_id}\n\n"
            f"⚠️ <b>تحذير:</b> سيتم حذف جميع الملفات أيضاً!\n"
            f"هل تريد المتابعة؟",
            parse_mode="HTML",
            reply_markup=confirm_kb("delete", "subject", subject_id)
        )
    except Exception as e:
        logger.error(f"Error in handle_admin_delete_subject: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء الحذف.")

async def handle_admin_open_file(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """فتح ملف في وضع الإدارة"""
    try:
        file_id = int(data)
        file_info = get_file_by_id(file_id)
        if not file_info:
            await send_message(update, context, "❌ الملف غير موجود.")
            return
            
        text = f"📄 <b>تفاصيل الملف</b>\n\n"
        text += f"📁 العنوان: {file_info['title']}\n"
        text += f"📝 الوصف: {file_info['description'] or 'لا يوجد'}\n"
        text += f"📥 التحميلات: {file_info['downloads']}\n"
        text += f"🆔 المعرف: {file_id}\n"
        text += f"📅 تاريخ الرفع: {file_info['created_at'][:10]}"
        
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🗑 حذف الملف", callback_data=f"admin_delete_file_{file_id}")],
            [InlineKeyboardButton("📑 نسخ الملف", callback_data=f"admin_copy_file_{file_id}")],
            [InlineKeyboardButton("◀️ رجوع", callback_data=f"admin_back_to_files_{file_info['subject_id']}")]
        ])
        
        await send_message(update, context, text, parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        logger.error(f"Error in handle_admin_open_file: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء فتح الملف.")

async def handle_admin_delete_file(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """طلب حذف ملف"""
    try:
        file_id = int(data)
        file_info = get_file_by_id(file_id)
        if not file_info:
            await send_message(update, context, "❌ الملف غير موجود.")
            return
            
        await send_message(update, context, 
            f"🗑 <b>حذف الملف</b>\n\n"
            f"📄 الملف: {file_info['title']}\n"
            f"📥 التحميلات: {file_info['downloads']}\n"
            f"🆔 المعرف: {file_id}\n\n"
            f"هل تريد المتابعة؟",
            parse_mode="HTML",
            reply_markup=confirm_kb("delete", "file", file_id)
        )
    except Exception as e:
        logger.error(f"Error in handle_admin_delete_file: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء الحذف.")

async def handle_admin_back_to_files(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """الرجوع إلى قائمة الملفات"""
    try:
        subject_id = int(data)
        subject_info = get_subject_info(subject_id)
        if not subject_info:
            await send_message(update, context, "❌ المادة غير موجودة.")
            return
            
        files = get_files_by_subject(subject_id)
        text = f"📖 المادة: {subject_info['name']}\n\n"
        text += f"📁 عدد الملفات: {len(files)}"
        
        await send_message(update, context, text, reply_markup=admin_files_kb(subject_id))
    except Exception as e:
        logger.error(f"Error in handle_admin_back_to_files: {e}")
        await send_message(update, context, "❌ حدث خطأ.")

async def handle_admin_back_to_subjects(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """الرجوع إلى قائمة المواد"""
    try:
        section_id = int(data)
        section_info = get_section_info(section_id)
        if not section_info:
            await send_message(update, context, "❌ القسم غير موجود.")
            return
            
        subjects = get_subjects(section_id)
        text = f"📂 القسم: {section_info['name']}\n\n"
        text += f"📖 عدد المواد: {len(subjects)}"
        
        await send_message(update, context, text, reply_markup=admin_subjects_kb(section_id))
    except Exception as e:
        logger.error(f"Error in handle_admin_back_to_subjects: {e}")
        await send_message(update, context, "❌ حدث خطأ.")

async def handle_admin_sections_root(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض الأقسام الرئيسية في الإدارة"""
    try:
        sections = get_sections()
        text = "📂 <b>الأقسام الرئيسية</b>\n\n"
        text += f"📂 عدد الأقسام: {len(sections)}"
        
        await send_message(update, context, text, parse_mode="HTML", reply_markup=admin_sections_kb())
    except Exception as e:
        logger.error(f"Error in handle_admin_sections_root: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء تحميل الأقسام.")

async def handle_admin_view_sections(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض الأقسام للتصفح"""
    await handle_admin_sections_root(update, context)

async def handle_admin_add_section(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """بدء إضافة قسم جديد"""
    try:
        user_id = update.effective_user.id
        set_user_state_db(user_id, {'state': 'adding_section'})
        await send_message(update, context, "📂 إضافة قسم جديد\n\nأرسل اسم القسم:")
    except Exception as e:
        logger.error(f"Error in handle_admin_add_section: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء إضافة القسم.")

async def handle_admin_add_subject_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض قائمة الأقسام لإضافة مادة"""
    try:
        await send_message(update, context, "📖 اختر القسم لإضافة مادة:", reply_markup=admin_add_subject_menu_kb())
    except Exception as e:
        logger.error(f"Error in handle_admin_add_subject_menu: {e}")

async def handle_admin_add_subject(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """بدء إضافة مادة جديدة"""
    try:
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            await send_message(update, context, "❌ ليس لديك صلاحية.")
            return
            
        if "|" in data:
            section_id = int(data.split("|")[1])
        else:
            section_id = int(data)
            
        set_user_state_db(user_id, {'state': 'waiting_for_subject_name', 'section_id': section_id})
        await send_message(update, context, "📝 أرسل اسم المادة الجديدة:")
    except Exception as e:
        logger.error(f"Error in handle_admin_add_subject: {e}")

async def handle_sections_page(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """التنقل بين صفحات الأقسام"""
    try:
        parts = data.split('_')
        if len(parts) >= 2:
            page = int(parts[0])
            parent_id = parts[1] if parts[1] != 'root' else None
            if parent_id and parent_id.isdigit():
                parent_id = int(parent_id)
            await browse_sections(update, context, parent_id, admin_mode=True, page=page)
    except Exception as e:
        logger.error(f"Error in handle_sections_page: {e}")
        await send_message(update, context, "❌ حدث خطأ في التنقل.")

async def handle_subjects_page(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """التنقل بين صفحات المواد"""
    try:
        parts = data.split('_')
        if len(parts) >= 2:
            page = int(parts[0])
            section_id = int(parts[1])
            await send_message(update, context, "📖 المواد:", reply_markup=admin_subjects_kb(section_id, page))
    except Exception as e:
        logger.error(f"Error in handle_subjects_page: {e}")
        await send_message(update, context, "❌ حدث خطأ في التنقل.")

async def handle_files_page(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """التنقل بين صفحات الملفات"""
    try:
        parts = data.split('_')
        if len(parts) >= 2:
            page = int(parts[0])
            subject_id = int(parts[1])
            await send_message(update, context, "📁 الملفات:", reply_markup=admin_files_kb(subject_id, page))
    except Exception as e:
        logger.error(f"Error in handle_files_page: {e}")
        await send_message(update, context, "❌ حدث خطأ في التنقل.")

# =========== المعالجات الحالية ===========
async def about_bot_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from utils_messages import read_about_text
    about_text = read_about_text()
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("◀️ الرئيسية", callback_data="main_menu")]])
    await send_message(update, context, f"ℹ️ عن البوت:\n\n{about_text}", reply_markup=kb)

async def handle_section(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    try:
        section_id = int(data)
        await show_section_content(update, context, section_id)
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing section data: {data}, error: {e}")
        await send_message(update, context, "❌ خطأ في معالجة الطلب.")

async def handle_subject(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    try:
        subject_id = int(data)
        await show_subject_files(update, context, subject_id)
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing subject data: {data}, error: {e}")
        await send_message(update, context, "❌ خطأ في معالجة الطلب.")

async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    try:
        file_id = int(data)
        await show_file_details(update, context, file_id)
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing file data: {data}, error: {e}")
        await send_message(update, context, "❌ خطأ في معالجة الطلب.")

async def handle_download_file(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    try:
        file_id = int(data)
        await send_file_to_user(update, context, file_id)
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing download data: {data}, error: {e}")
        await send_message(update, context, "❌ خطأ في معالجة الطلب.")

async def handle_back_section(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    try:
        section_id = int(data)
        section_info = get_section_info(section_id)
        if section_info and section_info.get("parent_id"):
            await browse_sections(update, context, section_info["parent_id"])
        else:
            await browse_sections(update, context, None)
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing back_section data: {data}, error: {e}")
        await browse_sections(update, context, None)

async def handle_back_subject(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    try:
        subject_id = int(data)
        subject_info = get_subject_info(subject_id)
        if subject_info:
            await show_section_content(update, context, subject_info["section_id"])
        else:
            await browse_sections(update, context, None)
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing back_subject data: {data}, error: {e}")
        await browse_sections(update, context, None)

async def handle_create_backup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    backup_path = create_backup()
    if backup_path:
        await send_message(update, context, "✅ تم إنشاء نسخة احتياطية بنجاح!", reply_markup=back_to_admin_kb())
    else:
        await send_message(update, context, "❌ فشل في إنشاء النسخة الاحتياطية.", reply_markup=back_to_admin_kb())

async def handle_restore_backup(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    try:
        backup_filename = data[len("restore_backup_"):]
        success = restore_backup(backup_filename)
        if success:
            await send_message(update, context, "✅ تم استعادة النسخة الاحتياطية بنجاح!", reply_markup=back_to_admin_kb())
        else:
            await send_message(update, context, "❌ فشل في استعادة النسخة الاحتياطية.", reply_markup=back_to_admin_kb())
    except Exception as e:
        logger.error(f"Error in restore backup: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء الاستعادة.", reply_markup=back_to_admin_kb())

async def handle_cancel_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    delete_user_state_db(user_id)
    await send_message(update, context, "❌ تم إلغاء البث الجماعي.", reply_markup=back_to_admin_kb())

async def handle_cancel_edit_about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    delete_user_state_db(user_id)
    await send_message(update, context, "❌ تم إلغاء التعديل.", reply_markup=back_to_admin_kb())

async def handle_confirm_delete_wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    try:
        parts = data.split("|")
        if len(parts) >= 4:
            item_type = parts[2]
            item_id = int(parts[3])
            await handle_confirm_delete(update, context, item_type, item_id)
        else:
            await send_message(update, context, "❌ بيانات حذف غير صالحة.", reply_markup=back_to_admin_kb())
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing delete data: {data}, error: {e}")
        await send_message(update, context, "❌ خطأ في معالجة الحذف.", reply_markup=back_to_admin_kb())

async def handle_remove_channel(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    try:
        identifier = data[len("remove_channel_"):]
        remove_force_channel(identifier)
        await send_message(update, context, "✅ تم حذف القناة.", reply_markup=back_to_admin_kb())
    except Exception as e:
        logger.error(f"Error removing channel: {e}")
        await send_message(update, context, "❌ فشل في حذف القناة.", reply_markup=back_to_admin_kb())

async def handle_admin_list_publishers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    publishers = list_publishers()
    await send_message(update, context, "📋 قائمة المشرفين:", reply_markup=admin_publishers_list_kb(publishers))

async def handle_remove_publisher_wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    try:
        publisher_id = int(data)
        await handle_remove_publisher(update, context, publisher_id)
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing publisher data: {data}, error: {e}")
        await send_message(update, context, "❌ خطأ في معالجة الطلب.", reply_markup=back_to_admin_kb())

# =========== ROUTING TABLE المحدثة ===========
ROUTING_TABLE = {
    # ---------------- الواجهة العامة ----------------
    "browse_sections_root": lambda update, context: browse_sections(update, context, None),
    "about_bot": about_bot_handler,
    "back_student": lambda update, context: send_message(update, context, "🔙 عدت إلى الواجهة:", reply_markup=student_main_kb()),
    "main_menu": show_main_menu,

    # ---------------- إدارة الأقسام والمواد ----------------
    "admin_sections": admin_manage_sections,
    "admin_sections_root": handle_admin_sections_root,
    "admin_view_sections": handle_admin_sections_root,
    "admin_add_section": handle_admin_add_section,
    "admin_open_section": lambda update, context, data: handle_admin_open_section(update, context, data),
    "admin_edit_section": lambda update, context, data: handle_admin_edit_section(update, context, data),
    "admin_delete_section": lambda update, context, data: handle_admin_delete_section(update, context, data),
    "admin_subjects": lambda update, context, data: handle_admin_open_subject(update, context, data),
    "admin_open_subject": lambda update, context, data: handle_admin_open_subject(update, context, data),
    "admin_edit_subject": lambda update, context, data: handle_admin_edit_subject(update, context, data),
    "admin_delete_subject": lambda update, context, data: handle_admin_delete_subject(update, context, data),
    "admin_add_subject": lambda update, context, data: handle_admin_add_subject(update, context, data),
    "admin_files": lambda update, context, data: handle_admin_open_file(update, context, data),
    "admin_open_file": lambda update, context, data: handle_admin_open_file(update, context, data),
    "admin_delete_file": lambda update, context, data: handle_admin_delete_file(update, context, data),
    "admin_copy_file": lambda update, context, data: admin_copy_file_handler(update, context, int(data)),
    "admin_add_file": upload_file_state,
    "admin_back_to_subjects": lambda update, context, data: handle_admin_back_to_subjects(update, context, data),
    "admin_back_to_files": lambda update, context, data: handle_admin_back_to_files(update, context, data),

    # ---------------- إدارة المشرفين ----------------
    "admin_publishers": manage_publishers,
    "admin_add_publisher": handle_add_publisher,
    "admin_list_publishers": lambda update, context: handle_admin_list_publishers(update, context),
    "admin_remove_publisher": lambda update, context: send_message(update, context, "🗑 اختر المشرف:", reply_markup=admin_remove_channel_kb()),
    "remove_publisher": lambda update, context, data: handle_remove_publisher_wrapper(update, context, data),

    # ---------------- إدارة القنوات ----------------
    "admin_channels": manage_channels,
    "admin_add_channel": handle_add_channel,
    "admin_remove_channel": lambda update, context: send_message(update, context, "🗑 اختر القناة:", reply_markup=admin_remove_channel_kb()),
    "remove_channel": lambda update, context, data: handle_remove_channel(update, context, data),

    # ---------------- البث والرسائل ----------------
    "admin_broadcast": admin_broadcast_handler,
    "confirm_broadcast": execute_broadcast,
    "admin_edit_about_bot": admin_edit_about_handler,
    "confirm_edit_about": execute_edit_about,

    # ---------------- النسخ الاحتياطي ----------------
    "admin_backup": manage_backups,
    "create_backup": lambda update, context: handle_create_backup(update, context),
    "restore_backup": lambda update, context, data: handle_restore_backup(update, context, data),

    # ---------------- إحصائيات ----------------
    "admin_stats": stats_cmd,

    # ---------------- التنقل ----------------
    "admin_panel": show_admin_panel,
    "back_admin": show_admin_panel,
    "cancel": cancel_operation,
    "noop": lambda update, context: None,  # زر بلا وظيفة

    # ---------------- أوامر التصفح العادية ----------------
    "section": lambda update, context, data: handle_section(update, context, data),
    "subject": lambda update, context, data: handle_subject(update, context, data),
    "file": lambda update, context, data: handle_file(update, context, data),
    "download_file": lambda update, context, data: handle_download_file(update, context, data),
    "back_section": lambda update, context, data: handle_back_section(update, context, data),
    "back_subject": lambda update, context, data: handle_back_subject(update, context, data),
    
    # ---------------- نسخ الملفات ----------------
    "confirm_copy_file": lambda update, context, data: admin_confirm_copy_file_handler(update, context, int(data)),
    "do_copy_file": admin_do_copy_file_handler,
    
    # ---------------- الحذف والتأكيد ----------------
    "confirm_delete": lambda update, context, data: handle_confirm_delete_wrapper(update, context, data),
}

async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    user_id = user.id
    data = query.data
    user_info = get_user_info(user_id)
    
    if user_info and user_info.get('is_banned', 0) == 1:
        await send_message(update, context, "❌ تم حظرك من استخدام البوت.")
        return
        
    if not await check_subscription(user_id, context):
        from db_manager import list_force_channels
        await force_subscription_message(update, context, list_force_channels())
        return
        
    try:
        handled = False
        for pattern, handler in ROUTING_TABLE.items():
            if data == pattern:
                await handler(update, context)
                handled = True
                break
            elif data.startswith(pattern + "_"):
                remaining_data = data[len(pattern) + 1:]
                await handler(update, context, remaining_data)
                handled = True
                break
                
        if not handled:
            # معالجات إضافية للأنماط الخاصة
            if data.startswith("admin_copy_file_"):
                file_id = int(data.split("_")[-1])
                await admin_copy_file_handler(update, context, file_id)
            elif data.startswith("confirm_copy_file_"):
                subject_id = int(data.split("_")[-1])
                await admin_confirm_copy_file_handler(update, context, subject_id)
            elif data == "do_copy_file":
                await admin_do_copy_file_handler(update, context)
            elif data.startswith("confirm|delete|"):
                await handle_confirm_delete_wrapper(update, context, data)
            elif data.startswith("admin_add_subject|"):
                await handle_admin_add_subject(update, context, data)
            else:
                await send_message(update, context, "❌ زر غير معروف.")
                
    except Exception as e:
        logger.error(f"Error in callback router for data '{data}': {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء معالجة الطلب.")

# معالج الرسائل النصية للإدارة
async def handle_admin_text_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة الرسائل النصية في وضع الإدارة"""
    try:
        user_id = update.effective_user.id
        state = get_user_state_db(user_id)
        
        if state:
            if state.get('state') == 'waiting_for_publisher':
                await process_add_publisher(update, context)
                return
            elif state.get('state') == 'waiting_for_channel':
                await process_add_channel(update, context)
                return
            elif state.get('state') == 'adding_section':
                await process_add_section(update, context)
                return
            elif state.get('state') == 'editing_section':
                await process_edit_section(update, context)
                return
            elif state.get('state') == 'editing_subject':
                await process_edit_subject(update, context)
                return
            elif state.get('state') == 'waiting_for_subject_name':
                await process_add_subject(update, context)
                return
            elif state.get('state') == 'waiting_for_broadcast_message':
                from handlers_admin import execute_broadcast
                set_user_state_db(user_id, {'state': 'broadcast_ready', 'broadcast_message': update.message.text})
                await send_message(update, context, 
                    "📢 هل تريد إرسال هذه الرسالة لجميع المستخدمين؟",
                    reply_markup=broadcast_confirm_kb()
                )
                return
            elif state.get('state') == 'waiting_for_about_text':
                from handlers_admin import execute_edit_about
                set_user_state_db(user_id, {'state': 'about_ready', 'about_text': update.message.text})
                await send_message(update, context,
                    "📝 هل تريد حفظ هذا النص كرسالة 'عن البوت'؟",
                    reply_markup=edit_about_confirm_kb()
                )
                return
        
        # إذا لم يكن في وضع إدارة، استخدم المعالج العادي
        from handlers_user import handle_message
        await handle_message(update, context)
        
    except Exception as e:
        logger.error(f"Error in handle_admin_text_messages: {e}")
        await send_message(update, context, "❌ حدث خطأ أثناء معالجة الرسالة.")