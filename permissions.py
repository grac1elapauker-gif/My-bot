import logging
from utils_messages import send_message
def is_admin(user_id: int) -> bool:
    """التحقق إذا كان المستخدم أدمن"""
    return user_id in config.ADMIN_IDS

def is_publisher(user_id: int) -> bool:
    """التحقق إذا كان المستخدم مشرفاً"""
    return user_id in config.PUBLISHER_IDS or user_id in config.ADMIN_IDS

def can_manage_content(user_id: int) -> bool:
    """التحقق إذا كان المستخدم يمكنه إدارة المحتوى"""
    return is_admin(user_id) or is_publisher(user_id)

def can_manage_users(user_id: int) -> bool:
    """التحقق إذا كان المستخدم يمكنه إدارة المستخدمين"""
    return is_admin(user_id)

def can_manage_settings(user_id: int) -> bool:
    """التحقق إذا كان المستخدم يمكنه إدارة الإعدادات"""
    return is_admin(user_id)