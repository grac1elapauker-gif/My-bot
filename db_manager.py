import sqlite3
import os
import json
from datetime import datetime
from typing import Optional, List, Tuple, Dict, Any, Union
import threading
import logging
from contextlib import contextmanager

logger = logging.getLogger(__name__)

DB_PATH = "edu_contents.db"
BACKUP_DIR = "backups"
local = threading.local()

@contextmanager
def db_connection():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Database error: {e}")
        raise
    finally:
        close_connection()

def get_connection():
    if not hasattr(local, 'connection'):
        try:
            local.connection = sqlite3.connect(DB_PATH, check_same_thread=False)
            local.connection.row_factory = sqlite3.Row
            local.connection.execute("PRAGMA foreign_keys = ON")
            local.connection.execute("PRAGMA journal_mode = WAL")
        except sqlite3.Error as e:
            logger.error(f"Error connecting to database: {e}")
            raise
    return local.connection

def close_connection():
    if hasattr(local, 'connection'):
        try:
            local.connection.close()
        except sqlite3.Error as e:
            logger.error(f"Error closing connection: {e}")
        finally:
            del local.connection

def init_db():
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)
    with db_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS sections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            parent_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(name, parent_id),
            FOREIGN KEY (parent_id) REFERENCES sections (id) ON DELETE CASCADE
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            section_id INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(name, section_id),
            FOREIGN KEY (section_id) REFERENCES sections (id) ON DELETE CASCADE
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            tg_file_id TEXT NOT NULL,
            file_name TEXT,
            file_type TEXT CHECK(file_type IN ('نظري', 'عملي')),
            semester TEXT,
            storage_message_id INTEGER,
            uploaded_by INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            downloads INTEGER DEFAULT 0,
            FOREIGN KEY (subject_id) REFERENCES subjects (id) ON DELETE CASCADE
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS mandatory_channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_identifier TEXT NOT NULL UNIQUE,
            chat_title TEXT NOT NULL,
            created_at TEXT
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS users_log (
            user_id INTEGER PRIMARY KEY,
            username TEXT CHECK(LENGTH(username) <= 100),
            first_name TEXT CHECK(LENGTH(first_name) <= 100),
            first_seen TEXT,
            last_seen TEXT,
            downloads INTEGER DEFAULT 0,
            last_download TEXT,
            language TEXT DEFAULT 'ar',
            is_banned INTEGER DEFAULT 0 CHECK(is_banned IN (0, 1))
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS publishers (
            user_id INTEGER PRIMARY KEY,
            added_by INTEGER,
            added_at TEXT,
            FOREIGN KEY (user_id) REFERENCES users_log (user_id)
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS texts (
            key TEXT PRIMARY KEY CHECK(LENGTH(key) <= 50),
            value TEXT CHECK(LENGTH(value) <= 4000),
            updated_at TEXT
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS user_states (
            user_id INTEGER PRIMARY KEY,
            state_json TEXT,
            updated_at TEXT
        )""")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_sections_parent ON sections(parent_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_subjects_section ON subjects(section_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_files_subject ON files(subject_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_files_downloads ON files(downloads)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_files_title ON files(title)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_users_last_seen ON users_log(last_seen)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_users_banned ON users_log(is_banned)")
        logger.info("Database initialized successfully")

def create_backup() -> str:
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"backup_{timestamp}.db"
        backup_path = os.path.join(BACKUP_DIR, backup_filename)
        close_connection()
        source_conn = sqlite3.connect(DB_PATH)
        backup_conn = sqlite3.connect(backup_path)
        with source_conn, backup_conn:
            source_conn.backup(backup_conn)
        source_conn.close()
        backup_conn.close()
        logger.info(f"Backup created: {backup_path}")
        return backup_path
    except Exception as e:
        logger.error(f"Error creating backup: {e}")
        return ""

def restore_backup(backup_filename: str) -> bool:
    try:
        backup_path = os.path.join(BACKUP_DIR, backup_filename)
        if not os.path.exists(backup_path):
            logger.error(f"Backup file not found: {backup_path}")
            return False
        close_connection()
        temp_path = DB_PATH + ".tmp"
        if os.path.exists(DB_PATH):
            os.rename(DB_PATH, temp_path)
        try:
            backup_conn = sqlite3.connect(backup_path)
            current_conn = sqlite3.connect(DB_PATH)
            with backup_conn, current_conn:
                backup_conn.backup(current_conn)
            backup_conn.close()
            current_conn.close()
            if os.path.exists(temp_path):
                os.remove(temp_path)
            logger.info(f"Backup restored: {backup_filename}")
            return True
        except Exception as restore_error:
            if os.path.exists(temp_path):
                os.rename(temp_path, DB_PATH)
            logger.error(f"Error restoring backup: {restore_error}")
            return False
    except Exception as e:
        logger.error(f"Error in restore process: {e}")
        return False

def list_backups() -> List[Dict[str, Any]]:
    backups = []
    try:
        for filename in os.listdir(BACKUP_DIR):
            if filename.endswith(".db") and filename.startswith("backup_"):
                filepath = os.path.join(BACKUP_DIR, filename)
                backups.append({
                    "filename": filename,
                    "created_at": datetime.fromtimestamp(os.path.getctime(filepath)).isoformat(),
                    "size": os.path.getsize(filepath)
                })
        backups.sort(key=lambda x: x["created_at"], reverse=True)
    except Exception as e:
        logger.error(f"Error listing backups: {e}")
    return backups

def add_section(name: str, parent_id: Optional[int] = None) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT OR IGNORE INTO sections (name, parent_id) VALUES (?, ?)",
                (name.strip(), parent_id)
            )
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error adding section: {e}")
        return False

def add_subject(name: str, section_id: int) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT OR IGNORE INTO subjects (name, section_id) VALUES (?, ?)",
                (name.strip(), section_id)
            )
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error adding subject: {e}")
        return False

def get_sections(parent_id: Optional[int] = None) -> List[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            if parent_id is None:
                cur.execute("SELECT id, name FROM sections WHERE parent_id IS NULL ORDER BY name")
            else:
                cur.execute("SELECT id, name FROM sections WHERE parent_id=? ORDER BY name", (parent_id,))
            return [dict(row) for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Error getting sections: {e}")
        return []

def get_subjects(section_id: int) -> List[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, name FROM subjects WHERE section_id=? ORDER BY name", (section_id,))
            return [dict(row) for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Error getting subjects: {e}")
        return []

def get_section_info(section_id: int) -> Optional[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, name, parent_id FROM sections WHERE id=?", (section_id,))
            row = cur.fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error(f"Error getting section info: {e}")
        return None

def get_subject_info(subject_id: int) -> Optional[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, name, section_id FROM subjects WHERE id=?", (subject_id,))
            row = cur.fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error(f"Error getting subject info: {e}")
        return None

def delete_section(section_id: int) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM sections WHERE id=?", (section_id,))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error deleting section: {e}")
        return False

def delete_subject(subject_id: int) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM subjects WHERE id=?", (subject_id,))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error deleting subject: {e}")
        return False

def update_section(section_id: int, new_name: str) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE sections SET name=? WHERE id=?", (new_name.strip(), section_id))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error updating section: {e}")
        return False

def update_subject(subject_id: int, new_name: str) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE subjects SET name=? WHERE id=?", (new_name.strip(), subject_id))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error updating subject: {e}")
        return False

def get_section_hierarchy(section_id: int) -> List[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                WITH RECURSIVE section_path(id, name, parent_id) AS (
                    SELECT id, name, parent_id
                    FROM sections WHERE id = ?
                    UNION ALL
                    SELECT s.id, s.name, s.parent_id
                    FROM sections s
                    JOIN section_path sp ON s.id = sp.parent_id
                )
                SELECT id, name, parent_id FROM section_path ORDER BY id
            """, (section_id,))
            return [dict(row) for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Error getting section hierarchy: {e}")
        return []

def get_children(parent_id: Optional[int] = None) -> List[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            if parent_id is None:
                cur.execute("""
                    SELECT id, name, 'section' as type 
                    FROM sections 
                    WHERE parent_id IS NULL 
                    ORDER BY name
                """)
            else:
                cur.execute("""
                    SELECT id, name, 'section' as type 
                    FROM sections 
                    WHERE parent_id = ?
                    UNION ALL
                    SELECT id, name, 'subject' as type 
                    FROM subjects 
                    WHERE section_id = ?
                    ORDER BY type, name
                """, (parent_id, parent_id))
            return [dict(row) for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Error in get_children: {e}")
        return []

def add_file_record(subject_id: int, title: str, description: str, tg_file_id: str,
                    file_name: str, file_type: str, semester: str, storage_message_id: int, uploaded_by: int) -> int:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            title_clean = (title or "").strip()
            description_clean = (description or "").strip()
            cur.execute("""
                INSERT INTO files (subject_id, title, description, tg_file_id, file_name, 
                                  file_type, semester, storage_message_id, uploaded_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (subject_id, title_clean, description_clean, tg_file_id, file_name,
                  file_type, semester, storage_message_id, uploaded_by))
            return cur.lastrowid
    except Exception as e:
        logger.error(f"Error adding file record: {e}")
        return 0

def get_files_by_subject(subject_id: int) -> List[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT id, title, description, tg_file_id, file_name, downloads
                FROM files 
                WHERE subject_id = ?
                ORDER BY downloads DESC
            """, (subject_id,))
            return [dict(row) for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Error getting files by subject: {e}")
        return []

def get_file_by_id(file_id: int) -> Optional[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT id, subject_id, title, description, tg_file_id, file_name, 
                       storage_message_id, downloads, created_at
                FROM files WHERE id=?
            """, (file_id,))
            row = cur.fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error(f"Error getting file by id: {e}")
        return None

def search_files(query: str, subject_id: Optional[int] = None,
                 file_type: Optional[str] = None, semester: Optional[str] = None) -> List[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            sql = """
                SELECT f.id, f.title, f.description, f.tg_file_id, f.file_name, 
                       f.downloads, s.name as subject_name, sec.name as section_name
                FROM files f
                JOIN subjects s ON f.subject_id = s.id
                JOIN sections sec ON s.section_id = sec.id
                WHERE (LOWER(f.title) LIKE LOWER(?) OR LOWER(f.description) LIKE LOWER(?) OR LOWER(s.name) LIKE LOWER(?))
            """
            params = [f"%{query}%", f"%{query}%", f"%{query}%"]
            if subject_id:
                sql += " AND f.subject_id = ?"
                params.append(subject_id)
            if file_type:
                sql += " AND f.file_type = ?"
                params.append(file_type)
            if semester:
                sql += " AND f.semester = ?"
                params.append(semester)
            sql += " ORDER BY f.downloads DESC LIMIT 50"
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Error searching files: {e}")
        return []

def increment_downloads(file_id: int) -> int:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                UPDATE files SET downloads = downloads + 1 
                WHERE id = ? 
                RETURNING downloads
            """, (file_id,))
            result = cur.fetchone()
            return result['downloads'] if result else 0
    except Exception as e:
        logger.error(f"Error incrementing downloads: {e}")
        return 0

def delete_file(file_id: int) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM files WHERE id=?", (file_id,))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error deleting file: {e}")
        return False

def update_file_storage_id(file_id: int, storage_message_id: int) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE files SET storage_message_id = ? WHERE id = ?", (storage_message_id, file_id))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error updating file storage id: {e}")
        return False

def copy_file_to_category(file_id: int, subject_id: int) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM files WHERE id=?", (file_id,))
            file_data = cur.fetchone()
            if not file_data:
                return False
            cur.execute("""
                INSERT INTO files (subject_id, title, description, tg_file_id, file_name, 
                                  file_type, semester, storage_message_id, uploaded_by, downloads)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (subject_id, file_data['title'], file_data['description'], file_data['tg_file_id'],
                  file_data['file_name'], file_data['file_type'], file_data['semester'],
                  file_data['storage_message_id'], file_data['uploaded_by'], 0))
            return True
    except Exception as e:
        logger.error(f"Error copying file: {e}")
        return False

def move_file_to_category(file_id: int, subject_id: int) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE files SET subject_id=? WHERE id=?", (subject_id, file_id))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error moving file: {e}")
        return False

def list_force_channels() -> List[Tuple]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT chat_identifier, chat_title FROM mandatory_channels ORDER BY id")
            return [(row[0], row[1]) for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Error listing force channels: {e}")
        return []

def add_force_channel(identifier: str, title: str = ""):
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            title_clean = (title or identifier).strip()
            cur.execute("""
                INSERT OR REPLACE INTO mandatory_channels (chat_identifier, chat_title, created_at) 
                VALUES (?,?,?)
            """, (identifier, title_clean, datetime.utcnow().isoformat()))
    except Exception as e:
        logger.error(f"Error adding force channel: {e}")

def remove_force_channel(identifier: str):
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM mandatory_channels WHERE chat_identifier=?", (identifier,))
    except Exception as e:
        logger.error(f"Error removing force channel: {e}")

def update_user_log(user_id: int, username: str, first_name: str):
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            now = datetime.utcnow().isoformat()
            username_clean = (username or "")[:100]
            first_name_clean = (first_name or "")[:100]
            cur.execute("""
                INSERT INTO users_log (user_id, username, first_name, first_seen, last_seen)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                last_seen = excluded.last_seen
            """, (user_id, username_clean, first_name_clean, now, now))
    except Exception as e:
        logger.error(f"Error updating user log: {e}")

def get_user_info(user_id: int) -> Optional[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT user_id, username, first_name, first_seen, last_seen, downloads, last_download, is_banned 
                FROM users_log WHERE user_id=?
            """, (user_id,))
            row = cur.fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error(f"Error getting user info: {e}")
        return None

def update_user_download(user_id: int):
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            now = datetime.utcnow().isoformat()
            cur.execute("""
                UPDATE users_log 
                SET downloads = downloads + 1, last_download = ? 
                WHERE user_id = ?
            """, (now, user_id))
    except Exception as e:
        logger.error(f"Error updating user download: {e}")

def get_all_users(limit: int = 1000, offset: int = 0) -> List[int]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT user_id FROM users_log ORDER BY user_id LIMIT ? OFFSET ?", (limit, offset))
            return [row[0] for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Error getting all users: {e}")
        return []

def ban_user(user_id: int, ban: bool) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM users_log WHERE user_id = ?", (user_id,))
            if not cur.fetchone():
                return False
            cur.execute("UPDATE users_log SET is_banned = ? WHERE user_id = ?", (1 if ban else 0, user_id))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error banning user: {e}")
        return False

def get_stats() -> Dict[str, Any]:
    stats = {
        'total_users': 0,
        'active_today': 0,
        'total_files': 0,
        'total_downloads': 0,
        'total_sections': 0,
        'total_subjects': 0,
        'top_files': [],
        'active_sections': []
    }
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM users_log")
            stats['total_users'] = cur.fetchone()[0] or 0
            cur.execute("""
                SELECT COUNT(*) FROM users_log 
                WHERE date(last_seen) = date('now', 'localtime')
            """)
            stats['active_today'] = cur.fetchone()[0] or 0
            cur.execute("SELECT COUNT(*), SUM(downloads) FROM files")
            files_stats = cur.fetchone()
            stats['total_files'] = files_stats[0] or 0
            stats['total_downloads'] = files_stats[1] or 0
            cur.execute("SELECT COUNT(*) FROM sections")
            stats['total_sections'] = cur.fetchone()[0] or 0
            cur.execute("SELECT COUNT(*) FROM subjects")
            stats['total_subjects'] = cur.fetchone()[0] or 0
            cur.execute("""
                SELECT title, downloads FROM files 
                ORDER BY downloads DESC LIMIT 5
            """)
            stats['top_files'] = [dict(row) for row in cur.fetchall()]
            cur.execute("""
                SELECT s.name, COUNT(f.id) as file_count
                FROM sections s
                LEFT JOIN subjects sub ON s.id = sub.section_id
                LEFT JOIN files f ON sub.id = f.subject_id
                GROUP BY s.id
                ORDER BY file_count DESC LIMIT 5
            """)
            stats['active_sections'] = [dict(row) for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
    return stats

def update_text(key: str, text: str) -> bool:
    try:
        if len(text) > 4000:
            text = text[:4000]
            logger.warning(f"Text truncated for key: {key}")
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                INSERT OR REPLACE INTO texts (key, value, updated_at) 
                VALUES (?, ?, ?)
            """, (key, text, datetime.utcnow().isoformat()))
            return True
    except Exception as e:
        logger.error(f"Error updating text: {e}")
        return False

def get_text(key: str) -> Optional[str]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT value FROM texts WHERE key = ?", (key,))
            result = cur.fetchone()
            return result[0] if result else None
    except Exception as e:
        logger.error(f"Error getting text: {e}")
        return None

def update_about_text(text: str) -> bool:
    return update_text('about', text)

def get_about_text() -> Optional[str]:
    return get_text('about')

def add_publisher(user_id: int, added_by: int) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM users_log WHERE user_id = ?", (user_id,))
            if not cur.fetchone():
                return False
            cur.execute("""
                INSERT OR IGNORE INTO publishers (user_id, added_by, added_at) 
                VALUES (?, ?, ?)
            """, (user_id, added_by, datetime.utcnow().isoformat()))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error adding publisher: {e}")
        return False

def remove_publisher(user_id: int) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM publishers WHERE user_id=?", (user_id,))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error removing publisher: {e}")
        return False

def list_publishers() -> List[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT p.user_id, u.username, u.first_name, p.added_at
                FROM publishers p
                LEFT JOIN users_log u ON p.user_id = u.user_id
                ORDER BY p.added_at
            """)
            return [dict(row) for row in cur.fetchall()]
    except Exception as e:
        logger.error(f"Error listing publishers: {e}")
        return []

def update_user_state(user_id: int, state: dict):
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            state_json = json.dumps(state)
            now = datetime.utcnow().isoformat()
            cur.execute("""
                INSERT INTO user_states (user_id, state_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                state_json = excluded.state_json,
                updated_at = excluded.updated_at
            """, (user_id, state_json, now))
    except Exception as e:
        logger.error(f"Error updating user state: {e}")

def get_user_state(user_id: int) -> Optional[dict]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT state_json FROM user_states WHERE user_id = ?", (user_id,))
            row = cur.fetchone()
            if row:
                return json.loads(row[0])
    except Exception as e:
        logger.error(f"Error getting user state: {e}")
    return None

def delete_user_state(user_id: int):
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM user_states WHERE user_id = ?", (user_id,))
    except Exception as e:
        logger.error(f"Error deleting user state: {e}")

def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT user_id, username, first_name 
                FROM users_log 
                WHERE username LIKE ? OR first_name LIKE ?
                LIMIT 1
            """, (f"%{username}%", f"%{username}%"))
            row = cur.fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error(f"Error getting user by username: {e}")
        return None

def update_file(file_id: int, title: str, description: Optional[str] = None) -> bool:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            title_clean = (title or "").strip()
            description_clean = (description or "").strip() if description is not None else None
            if description_clean is not None:
                cur.execute("UPDATE files SET title=?, description=? WHERE id=?",
                            (title_clean, description_clean, file_id))
            else:
                cur.execute("UPDATE files SET title=? WHERE id=?", (title_clean, file_id))
            return cur.rowcount > 0
    except Exception as e:
        logger.error(f"Error updating file: {e}")
        return False

def get_file_stats(file_id: int) -> Optional[Dict[str, Any]]:
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT f.id, f.title, f.downloads, f.created_at, 
                       u.user_id, u.username, u.first_name
                FROM files f
                LEFT JOIN users_log u ON f.uploaded_by = u.user_id
                WHERE f.id=?
            """, (file_id,))
            row = cur.fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error(f"Error getting file stats: {e}")
        return None

def get_categories_db(parent_id=None) -> List[Dict[str, Any]]:
    return get_sections(parent_id)
# أضف هذه الدوال في نهاية الملف قبل init_db()

def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    """البحث عن مستخدم باليوزرنيم أو الاسم أو المعرف"""
    try:
        with db_connection() as conn:
            cur = conn.cursor()
            
            # إذا كان رقم، البحث بالمعرف
            if username.isdigit():
                cur.execute("SELECT user_id, username, first_name FROM users_log WHERE user_id = ?", (int(username),))
            else:
                # البحث باليوزرنيم أو الاسم
                search_term = f"%{username}%"
                cur.execute("""
                    SELECT user_id, username, first_name 
                    FROM users_log 
                    WHERE username LIKE ? OR first_name LIKE ? 
                    LIMIT 1
                """, (search_term, search_term))
            
            row = cur.fetchone()
            return dict(row) if row else None
    except Exception as e:
        logger.error(f"Error getting user by username: {e}")
        return None

def extract_user_id_from_input(input_text: str) -> Optional[int]:
    """استخراج معرف المستخدم من المدخلات المختلفة"""
    try:
        # إذا كان رقم مباشر
        if input_text.isdigit():
            return int(input_text)
        
        # إذا كان يوزرنيم @username
        if input_text.startswith('@'):
            user_info = 
get_user_by_username(input_text)
        return user_info['user_id'] if user_info else None
        
    except Exception as e:
        logger.error(f"Error extracting user ID: {e}")
        return None

def extract_channel_info_from_input(input_text: str) -> tuple:
    """استخراج معلومات القناة من المدخلات المختلفة"""
    try:
        # إذا كان يوزرنيم @channel
        if input_text.startswith('@'):
            return input_text, input_text
        
        # إذا كان معرف قناة -100123456789
        if input_text.startswith('-100') and input_text[4:].isdigit():
            return input_text, f"قناة {input_text}"
        
        # إذا كان رابط t.me/channel
        if 't.me/' in input_text:
            parts = input_text.split('/')
            channel_id = parts[-1].split('?')[0]
            if channel_id.startswith('+'):
                channel_id = channel_id[1:]
            return f"@{channel_id}", f"@{channel_id}"
        
        # إذا كان اسم قناة بدون @
        return f"@{input_text}", f"@{input_text}"
        
    except Exception as e:
        logger.error(f"Error extracting channel info: {e}")
        return None, None
init_db()