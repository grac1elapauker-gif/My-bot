# 📂 keyboards.py - النسخة النهائية المصححة
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
import logging
import db_manager
import config

logger = logging.getLogger(__name__)

def _safe_db_operation(operation, *args, default=None, **kwargs):
    try:
        return operation(*args, **kwargs)
    except Exception as e:
        logger.error(f"Database error in {operation.__name__}: {e}")
        return default

def _safe_get_sections(parent_id=None):
    return _safe_db_operation(db_manager.get_sections, parent_id, default=[])

def _safe_get_subjects(section_id):
    return _safe_db_operation(db_manager.get_subjects, section_id, default=[])

def _safe_get_files_by_subject(subject_id):
    return _safe_db_operation(db_manager.get_files_by_subject, subject_id, default=[])

def _safe_list_mandatory_channels():
    return _safe_db_operation(db_manager.list_force_channels, default=[])

def _paginate_items(items, page: int, items_per_page: int = 8):
    total_items = len(items)
    total_pages = (total_items + items_per_page - 1) // items_per_page

    if page < 1:
        page = 1
    elif page > total_pages:
        page = total_pages

    start_idx = (page - 1) * items_per_page
    end_idx = start_idx + items_per_page

    return items[start_idx:end_idx], page, total_pages

def student_main_kb():
    kb = [
        [InlineKeyboardButton("📚 الأقسام", callback_data="browse_sections_root")],
        [InlineKeyboardButton("🔎 بحث", callback_data="start_search")],
        [InlineKeyboardButton("ℹ️ عن البوت", callback_data="about_bot")],
        [InlineKeyboardButton("📞 تواصل مع المطور", url=f"https://t.me/{config.DEVELOPER_TG.lstrip('@')}")]
    ]
    return InlineKeyboardMarkup(kb)

def admin_main_kb():
    kb = [
        [InlineKeyboardButton("📂 إدارة الأقسام/المواد", callback_data="admin_sections")],
        [InlineKeyboardButton("📤 رفع ملف", callback_data="admin_add_file")],
        [InlineKeyboardButton("📣 إدارة القنوات", callback_data="admin_channels")],
        [InlineKeyboardButton("👥 إدارة المشرفين", callback_data="admin_publishers")],
        [InlineKeyboardButton("📊 إحصائيات", callback_data="admin_stats")],
        [InlineKeyboardButton("💾 النسخ الاحتياطي", callback_data="admin_backup")],
        [InlineKeyboardButton("📢 رسالة لجميع المستخدمين", callback_data="admin_broadcast")],
        [InlineKeyboardButton("✏️ تعديل رسالة عن البوت", callback_data="admin_edit_about_bot")],
        [InlineKeyboardButton("⬅️ رجوع للواجهة العامة", callback_data="back_student")]
    ]
    return InlineKeyboardMarkup(kb)

def back_to_main_kb(is_admin=False):
    if is_admin:
        return admin_main_kb()
    return student_main_kb()

def sections_kb(parent_id=None, include_back=False, back_target=None, admin_mode=False, page: int = 1):
    sections = _safe_get_sections(parent_id)
    keyboard = []

    if not sections:
        keyboard.append([InlineKeyboardButton("📭 لا توجد أقسام هنا", callback_data="noop")])
    else:
        paginated_sections, current_page, total_pages = _paginate_items(sections, page)

        for s in paginated_sections:
            if admin_mode:
                keyboard.append([
                    InlineKeyboardButton(f"📂 {s['name']}", callback_data=f"admin_open_section_{s['id']}"),
                    InlineKeyboardButton("✏️", callback_data=f"admin_edit_section_{s['id']}"),
                    InlineKeyboardButton("🗑", callback_data=f"admin_delete_section_{s['id']}")
                ])
            else:
                keyboard.append([InlineKeyboardButton(f"📂 {s['name']}", callback_data=f"section_{s['id']}")])

        if total_pages > 1:
            nav_buttons = []
            if current_page > 1:
                nav_buttons.append(InlineKeyboardButton("◀️ السابق",
                                                        callback_data=f"sections_page_{current_page - 1}_{parent_id or 'root'}"))

            nav_buttons.append(InlineKeyboardButton(f"📄 {current_page}/{total_pages}", callback_data="noop"))

            if current_page < total_pages:
                nav_buttons.append(InlineKeyboardButton("▶️ التالي",
                                                        callback_data=f"sections_page_{current_page + 1}_{parent_id or 'root'}"))

            keyboard.append(nav_buttons)

    if include_back:
        bt = back_target or "back_main"
        if parent_id:
            keyboard.append([InlineKeyboardButton("⬅️ رجوع", callback_data=f"back_section_{parent_id}")])
        else:
            keyboard.append([InlineKeyboardButton("⬅️ رجوع", callback_data="main_menu")])

    if admin_mode:
        keyboard.append([InlineKeyboardButton("➕ إضافة قسم جديد", callback_data="admin_add_section")])
        keyboard.append([InlineKeyboardButton("⬅️ رجوع للإدارة", callback_data="admin_panel")])

    return InlineKeyboardMarkup(keyboard)

def subjects_kb(section_id, include_back=True, admin_mode=False, page: int = 1):
    subjects = _safe_get_subjects(section_id)
    keyboard = []

    if not subjects:
        keyboard.append([InlineKeyboardButton("📭 لا توجد مواد هنا", callback_data="noop")])
    else:
        paginated_subjects, current_page, total_pages = _paginate_items(subjects, page)

        for sub in paginated_subjects:
            if admin_mode:
                keyboard.append([
                    InlineKeyboardButton(f"📖 {sub['name']}", callback_data=f"admin_open_subject_{sub['id']}"),
                    InlineKeyboardButton("✏️", callback_data=f"admin_edit_subject_{sub['id']}"),
                    InlineKeyboardButton("🗑", callback_data=f"admin_delete_subject_{sub['id']}")
                ])
            else:
                keyboard.append([InlineKeyboardButton(f"📖 {sub['name']}", callback_data=f"subject_{sub['id']}")])

        if total_pages > 1:
            nav_buttons = []
            if current_page > 1:
                nav_buttons.append(
                    InlineKeyboardButton("◀️ السابق", callback_data=f"subjects_page_{current_page - 1}_{section_id}"))

            nav_buttons.append(InlineKeyboardButton(f"📄 {current_page}/{total_pages}", callback_data="noop"))

            if current_page < total_pages:
                nav_buttons.append(
                    InlineKeyboardButton("▶️ التالي", callback_data=f"subjects_page_{current_page + 1}_{section_id}"))

            keyboard.append(nav_buttons)

    if include_back:
        if admin_mode:
            keyboard.append([InlineKeyboardButton("⬅️ رجوع للأقسام", callback_data="admin_sections_root")])
        else:
            keyboard.append([InlineKeyboardButton("⬅️ رجوع", callback_data=f"back_subject_{section_id}")])

    if admin_mode:
        keyboard.append([InlineKeyboardButton("➕ إضافة مادة جديدة", callback_data=f"admin_add_subject|{section_id}")])

    return InlineKeyboardMarkup(keyboard)

def files_kb(subject_id, include_back=True, admin_mode=False, page: int = 1):
    files = _safe_get_files_by_subject(subject_id)
    keyboard = []

    if not files:
        keyboard.append([InlineKeyboardButton("📭 لا توجد ملفات هنا", callback_data="noop")])
    else:
        paginated_files, current_page, total_pages = _paginate_items(files, page, items_per_page=6)

        for f in paginated_files:
            title = f.get('title') or f.get('file_name') or f"ملف {f['id']}"
            if admin_mode:
                keyboard.append([
                    InlineKeyboardButton(f"📄 {title[:25]}", callback_data=f"admin_open_file_{f['id']}"),
                    InlineKeyboardButton("🗑", callback_data=f"admin_delete_file_{f['id']}")
                ])
                keyboard.append([
                    InlineKeyboardButton("📑 نسخ ملف", callback_data=f"admin_copy_file_{f['id']}")
                ])
            else:
                keyboard.append([InlineKeyboardButton(
                    f"📄 {title[:30]} ({f.get('downloads', 0)} 📥)",
                    callback_data=f"file_{f['id']}"
                )])

        if total_pages > 1:
            nav_buttons = []
            if current_page > 1:
                nav_buttons.append(
                    InlineKeyboardButton("◀️ السابق", callback_data=f"files_page_{current_page - 1}_{subject_id}"))

            nav_buttons.append(InlineKeyboardButton(f"📄 {current_page}/{total_pages}", callback_data="noop"))

            if current_page < total_pages:
                nav_buttons.append(
                    InlineKeyboardButton("▶️ التالي", callback_data=f"files_page_{current_page + 1}_{subject_id}"))

            keyboard.append(nav_buttons)

    if include_back:
        back_callback = f"back_subject_{subject_id}"
        if admin_mode:
            back_callback = f"admin_back_to_subjects_{subject_id}"

        keyboard.append([InlineKeyboardButton("⬅️ رجوع", callback_data=back_callback)])

    if admin_mode:
        keyboard.append([InlineKeyboardButton("➕ رفع ملف جديد", callback_data=f"admin_add_file|{subject_id}")])

    return InlineKeyboardMarkup(keyboard)

def choose_subject_kb():
    """
    لوحة اختيار المادة لنسخ ملف إليها (للاستخدام مع نسخ الملفات فقط)
    تظهر كل المواد في النظام وتعيد callback_data بصيغة confirm_copy_file_{subject_id}
    """
    subjects = []
    sections = _safe_get_sections()
    
    for section in sections:
        section_subjects = _safe_get_subjects(section['id'])
        for sub in section_subjects:
            subjects.append({
                'id': sub['id'],
                'name': f"{section['name']} - {sub['name']}",
                'section_name': section['name']
            })

    keyboard = []
    for sub in subjects:
        keyboard.append([InlineKeyboardButton(
            sub['name'], 
            callback_data=f"confirm_copy_file_{sub['id']}"
        )])

    keyboard.append([InlineKeyboardButton("❌ إلغاء", callback_data="cancel")])
    return InlineKeyboardMarkup(keyboard)

def file_actions_kb(file_id, subject_id=None, admin_mode=False):
    kb = []
    if admin_mode:
        kb.append([InlineKeyboardButton("🗑 حذف الملف", callback_data=f"admin_delete_file_{file_id}")])
        kb.append([InlineKeyboardButton("📊 إحصائيات الملف", callback_data=f"admin_file_stats_{file_id}")])
    else:
        kb.append([InlineKeyboardButton("⬇️ تحميل الآن", callback_data=f"download_file_{file_id}")])

    if subject_id:
        if admin_mode:
            kb.append([InlineKeyboardButton("⬅️ رجوع للملفات", callback_data=f"admin_back_to_files_{subject_id}")])
        else:
            kb.append([InlineKeyboardButton("⬅️ رجوع", callback_data=f"back_subject_{subject_id}")])

    return InlineKeyboardMarkup(kb)

def edit_file_kb(file_id):
    kb = [
        [InlineKeyboardButton("✅ حفظ التعديل", callback_data=f"confirm_edit_file_{file_id}")],
        [InlineKeyboardButton("❌ إلغاء", callback_data="cancel_edit_file")]
    ]
    return InlineKeyboardMarkup(kb)

def admin_sections_root_kb():
    keyboard = [
        [InlineKeyboardButton("📂 إضافة قسم رئيسي", callback_data="admin_add_section")],
        [InlineKeyboardButton("📋 عرض الأقسام", callback_data="admin_view_sections")],
        [InlineKeyboardButton("⬅️ رجوع للإدارة", callback_data="admin_panel")]
    ]
    return InlineKeyboardMarkup(keyboard)

def admin_sections_kb(parent_id=None, page: int = 1):
    sections = _safe_get_sections(parent_id)
    keyboard = []

    if sections:
        paginated_sections, current_page, total_pages = _paginate_items(sections, page)

        for s in paginated_sections:
            keyboard.append([
                InlineKeyboardButton(f"📂 {s['name']}", callback_data=f"admin_open_section_{s['id']}"),
                InlineKeyboardButton("✏️", callback_data=f"admin_edit_section_{s['id']}"),
                InlineKeyboardButton("🗑", callback_data=f"admin_delete_section_{s['id']}")
            ])

        if total_pages > 1:
            nav_buttons = []
            if current_page > 1:
                nav_buttons.append(InlineKeyboardButton("◀️ السابق",
                                                        callback_data=f"admin_sections_page_{current_page - 1}_{parent_id or 'root'}"))

            nav_buttons.append(InlineKeyboardButton(f"📄 {current_page}/{total_pages}", callback_data="noop"))

            if current_page < total_pages:
                nav_buttons.append(InlineKeyboardButton("▶️ التالي",
                                                        callback_data=f"admin_sections_page_{current_page + 1}_{parent_id or 'root'}"))

            keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton("➕ إضافة قسم جديد", callback_data="admin_add_section")])

    if parent_id:
        section_info = _safe_db_operation(db_manager.get_section_info, parent_id, default={})
        if section_info and section_info.get("parent_id"):
            keyboard.append(
                [InlineKeyboardButton("⬅️ رجوع", callback_data=f"admin_back_section_{section_info['parent_id']}")])
        else:
            keyboard.append([InlineKeyboardButton("⬅️ رجوع للأقسام الرئيسية", callback_data="admin_sections_root")])
    else:
        keyboard.append([InlineKeyboardButton("⬅️ رجوع للإدارة", callback_data="admin_panel")])

    return InlineKeyboardMarkup(keyboard)

def admin_subjects_kb(section_id, page: int = 1):
    subjects = _safe_get_subjects(section_id)
    keyboard = []

    if subjects:
        paginated_subjects, current_page, total_pages = _paginate_items(subjects, page)

        for s in paginated_subjects:
            keyboard.append([
                InlineKeyboardButton(f"📖 {s['name']}", callback_data=f"admin_open_subject_{s['id']}"),
                InlineKeyboardButton("✏️", callback_data=f"admin_edit_subject_{s['id']}"),
                InlineKeyboardButton("🗑", callback_data=f"admin_delete_subject_{s['id']}")
            ])

        if total_pages > 1:
            nav_buttons = []
            if current_page > 1:
                nav_buttons.append(InlineKeyboardButton("◀️ السابق",
                                                        callback_data=f"admin_subjects_page_{current_page - 1}_{section_id}"))

            nav_buttons.append(InlineKeyboardButton(f"📄 {current_page}/{total_pages}", callback_data="noop"))

            if current_page < total_pages:
                nav_buttons.append(InlineKeyboardButton("▶️ التالي",
                                                        callback_data=f"admin_subjects_page_{current_page + 1}_{section_id}"))

            keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton("➕ إضافة مادة", callback_data=f"admin_add_subject|{section_id}")])
    keyboard.append([InlineKeyboardButton("⬅️ رجوع للأقسام", callback_data="admin_sections_root")])

    return InlineKeyboardMarkup(keyboard)

def admin_files_kb(subject_id, page: int = 1):
    files = _safe_get_files_by_subject(subject_id)
    keyboard = []

    if files:
        paginated_files, current_page, total_pages = _paginate_items(files, page, items_per_page=5)

        for f in paginated_files:
            title = f.get('title') or f.get('file_name') or f"ملف {f['id']}"
            keyboard.append([
                InlineKeyboardButton(f"📄 {title[:25]}", callback_data=f"admin_open_file_{f['id']}"),
                InlineKeyboardButton("🗑", callback_data=f"admin_delete_file_{f['id']}")
            ])
            keyboard.append([
                InlineKeyboardButton("📑 نسخ ملف", callback_data=f"admin_copy_file_{f['id']}")
            ])

        if total_pages > 1:
            nav_buttons = []
            if current_page > 1:
                nav_buttons.append(InlineKeyboardButton("◀️ السابق",
                                                        callback_data=f"admin_files_page_{current_page - 1}_{subject_id}"))

            nav_buttons.append(InlineKeyboardButton(f"📄 {current_page}/{total_pages}", callback_data="noop"))

            if current_page < total_pages:
                nav_buttons.append(InlineKeyboardButton("▶️ التالي",
                                                        callback_data=f"admin_files_page_{current_page + 1}_{subject_id}"))

            keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton("➕ رفع ملف جديد", callback_data=f"admin_add_file|{subject_id}")])
    keyboard.append([InlineKeyboardButton("⬅️ رجوع للمواد", callback_data=f"admin_back_to_subjects_{subject_id}")])

    return InlineKeyboardMarkup(keyboard)

def channels_kb():
    rows = _safe_list_mandatory_channels()
    keyboard = []

    for ch in rows:
        if isinstance(ch, (list, tuple)) and len(ch) >= 2:
            cid = ch[0]
            uname = ch[1]
            label = uname or str(cid)
            if uname and isinstance(uname, str) and uname.startswith('@'):
                keyboard.append([InlineKeyboardButton(f"🔗 {label}", url=f"https://t.me/{uname.lstrip('@')}")])
            else:
                keyboard.append([InlineKeyboardButton(f"🔗 {label}", callback_data=f"channel_{cid}")])

    keyboard.append([InlineKeyboardButton("✅ تم الاشتراك - تحقق الآن", callback_data="check_subscription")])
    return InlineKeyboardMarkup(keyboard)

def admin_manage_channels_kb():
    keyboard = [
        [InlineKeyboardButton("➕ إضافة قناة", callback_data="admin_add_channel")],
        [InlineKeyboardButton("🗑 حذف قناة", callback_data="admin_remove_channel")],
        [InlineKeyboardButton("⬅️ رجوع", callback_data="back_admin")]
    ]
    return InlineKeyboardMarkup(keyboard)

def admin_manage_publishers_kb():
    keyboard = [
        [InlineKeyboardButton("➕ إضافة مشرف", callback_data="admin_add_publisher")],
        [InlineKeyboardButton("🗑 حذف مشرف", callback_data="admin_remove_publisher")],
        [InlineKeyboardButton("📋 قائمة المشرفين", callback_data="admin_list_publishers")],
        [InlineKeyboardButton("⬅️ رجوع", callback_data="back_admin")]
    ]
    return InlineKeyboardMarkup(keyboard)

def confirm_kb(action, item_type, item_id):
    kb = [
        [InlineKeyboardButton("✅ تأكيد", callback_data=f"confirm|{action}|{item_type}|{item_id}")],
        [InlineKeyboardButton("❌ إلغاء", callback_data="cancel")]
    ]
    return InlineKeyboardMarkup(kb)

def search_filters_kb(filters_dict=None):
    if filters_dict is None:
        filters_dict = {}

    kb = [
        [InlineKeyboardButton("🔍 بحث بدون فلاتر", callback_data="search_no_filters")],
        [InlineKeyboardButton("📂 فلترة حسب القسم", callback_data="filter_by_category")],
        [InlineKeyboardButton("📝 فلترة حسب النوع", callback_data="filter_by_type")],
        [InlineKeyboardButton("📅 فلترة حسب الفصل", callback_data="filter_by_semester")],
        [InlineKeyboardButton("❌ مسح الفلاتر", callback_data="clear_filters")]
    ]

    active_filters = []
    if filters_dict.get('category'):
        active_filters.append(f"قسم: {filters_dict['category']}")
    if filters_dict.get('file_type'):
        active_filters.append(f"نوع: {filters_dict['file_type']}")
    if filters_dict.get('semester'):
        active_filters.append(f"فصل: {filters_dict['semester']}")

    if active_filters:
        kb.insert(0, [InlineKeyboardButton(f"🔧 الفلاتر: {', '.join(active_filters)}", callback_data="show_filters")])

    kb.append([InlineKeyboardButton("⬅️ رجوع", callback_data="main_menu")])

    return InlineKeyboardMarkup(kb)

def backup_management_kb():
    backups = _safe_db_operation(db_manager.list_backups, default=[])
    keyboard = []

    keyboard.append([InlineKeyboardButton("🔄 إنشاء نسخة جديدة", callback_data="create_backup")])

    if backups:
        for backup in backups[:3]:
            keyboard.append([InlineKeyboardButton(
                f"⏪ استعادة {backup['filename']}",
                callback_data=f"restore_backup_{backup['filename']}"
            )])

    keyboard.append([InlineKeyboardButton("📋 قائمة النسخ", callback_data="list_backups")])
    keyboard.append([InlineKeyboardButton("⬅️ رجوع للإدارة", callback_data="admin_panel")])

    return InlineKeyboardMarkup(keyboard)

def move_single_file_destinations_kb():
    sections = _safe_get_sections()
    keyboard = []

    for section in sections:
        keyboard.append([InlineKeyboardButton(
            f"📂 {section['name']}",
            callback_data=f"dest_move_{section['id']}"
        )])

    keyboard.append([InlineKeyboardButton("❌ إلغاء", callback_data="cancel")])

    return InlineKeyboardMarkup(keyboard)

def broadcast_confirm_kb():
    kb = [
        [InlineKeyboardButton("✅ نعم، أرسل للجميع", callback_data="confirm_broadcast")],
        [InlineKeyboardButton("❌ إلغاء", callback_data="cancel")]
    ]
    return InlineKeyboardMarkup(kb)

def edit_about_confirm_kb():
    kb = [
        [InlineKeyboardButton("✅ نعم، تعديل النص", callback_data="confirm_edit_about")],
        [InlineKeyboardButton("❌ إلغاء", callback_data="cancel")]
    ]
    return InlineKeyboardMarkup(kb)

def noop_kb():
    return InlineKeyboardMarkup([[InlineKeyboardButton("حسناً", callback_data="noop")]])

def back_to_admin_kb():
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ رجوع للإدارة", callback_data="admin_panel")]])

def back_to_main_menu_kb():
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ رجوع", callback_data="main_menu")]])

def admin_add_subject_menu_kb():
    sections = _safe_get_sections()
    keyboard = []

    for section in sections:
        keyboard.append([InlineKeyboardButton(
            section["name"],
            callback_data=f"admin_add_subject|{section['id']}"
        )])

    keyboard.append([InlineKeyboardButton("⬅️ رجوع", callback_data="admin_sections")])

    return InlineKeyboardMarkup(keyboard)

def admin_remove_channel_kb():
    channels = _safe_list_mandatory_channels()
    keyboard = []

    for i, (identifier, title) in enumerate(channels, 1):
        label = title or identifier
        keyboard.append([InlineKeyboardButton(
            f"🗑 {label}",
            callback_data=f"remove_channel_{identifier}"
        )])

    keyboard.append([InlineKeyboardButton("⬅️ رجوع", callback_data="admin_channels")])

    return InlineKeyboardMarkup(keyboard)

def admin_publishers_list_kb(publishers):
    keyboard = []

    for publisher in publishers:
        display_name = publisher.get('username', f"المستخدم {publisher['user_id']}")
        keyboard.append([InlineKeyboardButton(
            f"👤 {display_name}",
            callback_data=f"view_publisher_{publisher['user_id']}"
        )])

    keyboard.append([InlineKeyboardButton("➕ إضافة مشرف", callback_data="admin_add_publisher")])
    keyboard.append([InlineKeyboardButton("⬅️ رجوع", callback_data="admin_panel")])

    return InlineKeyboardMarkup(keyboard)

def admin_remove_publisher_kb(publishers):
    keyboard = []

    for publisher in publishers:
        display_name = publisher.get('username', f"المستخدم {publisher['user_id']}")
        keyboard.append([InlineKeyboardButton(
            f"🗑 {display_name}",
            callback_data=f"remove_publisher_{publisher['user_id']}"
        )])

    keyboard.append([InlineKeyboardButton("⬅️ رجوع", callback_data="admin_publishers")])

    return InlineKeyboardMarkup(keyboard)

def choose_subject_for_upload_kb(page: int = 1):
    """
    لوحة مفاتيح جديدة تتيح للأدمن اختيار المادة التي يريد رفع ملف جديد إليها.
    """
    subjects = []
    # نحصل على كل الأقسام ثم كل المواد داخلها
    sections = _safe_get_sections()
    for section in sections:
        section_subjects = _safe_get_subjects(section['id'])
        for sub in section_subjects:
            subjects.append({
                'id': sub['id'],
                'name': f"{section['name']} / {sub['name']}"
            })
    
    # فرز المواد أبجدياً لسهولة الوصول
    subjects.sort(key=lambda x: x['name'])
    
    keyboard = []
    if subjects:
        # استخدام نظام الصفحات إذا كانت المواد كثيرة
        paginated_subjects, current_page, total_pages = _paginate_items(subjects, page, items_per_page=10)

        for sub in paginated_subjects:
            keyboard.append([InlineKeyboardButton(
                sub['name'], 
                callback_data=f"select_subject_upload_{sub['id']}"
            )])

        if total_pages > 1:
            nav_buttons = []
            if current_page > 1:
                nav_buttons.append(InlineKeyboardButton("◀️", callback_data=f"upload_subject_page_{current_page - 1}"))
            nav_buttons.append(InlineKeyboardButton(f"{current_page}/{total_pages}", callback_data="noop"))
            if current_page < total_pages:
                nav_buttons.append(InlineKeyboardButton("▶️", callback_data=f"upload_subject_page_{current_page + 1}"))
            keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton("⬅️ رجوع", callback_data="admin_panel")])
    return InlineKeyboardMarkup(keyboard)