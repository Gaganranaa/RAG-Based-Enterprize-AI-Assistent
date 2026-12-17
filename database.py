
import os
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "enterprise.db"


def get_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'employee',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            uploaded_by INTEGER,
            uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(uploaded_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER NOT NULL,
            page_number INTEGER NOT NULL,
            content TEXT NOT NULL,
            embedding BLOB NOT NULL,
            FOREIGN KEY(document_id) REFERENCES documents(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT DEFAULT 'New chat',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(chat_id) REFERENCES chats(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original_filename TEXT NOT NULL,
            stored_filename TEXT NOT NULL,
            file_path TEXT NOT NULL,
            mime_type TEXT NOT NULL,
            description TEXT,
            embedding BLOB,
            uploaded_by INTEGER,
            uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(uploaded_by) REFERENCES users(id)
        );
        """)

        # Create four default admin accounts from .env
        for i in range(1, 5):
            username = os.getenv(f"ADMIN{i}_USERNAME")
            password = os.getenv(f"ADMIN{i}_PASSWORD")

            if not username or not password:
                continue

            existing = db.execute(
                "SELECT id FROM users WHERE username = ?",
                (username,)
            ).fetchone()

            if not existing:
                db.execute(
                    """INSERT INTO users
                       (username, password_hash, role)
                       VALUES (?, ?, 'admin')""",
                    (username, generate_password_hash(password))
                )


def register_user(username, password):
    with get_db() as db:
        db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'employee')",
            (username, generate_password_hash(password))
        )


def authenticate_user(username, password):
    with get_db() as db:
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

    if user and check_password_hash(user["password_hash"], password):
        return dict(user)

    return None


def get_documents():
    with get_db() as db:
        rows = db.execute("""
            SELECT documents.*, users.username AS uploader,
                   (SELECT COUNT(*) FROM chunks
                    WHERE chunks.document_id = documents.id) AS chunk_count
            FROM documents
            LEFT JOIN users ON users.id = documents.uploaded_by
            ORDER BY documents.uploaded_at DESC
        """).fetchall()

    return [dict(row) for row in rows]


def add_document(filename, uploaded_by):
    with get_db() as db:
        cursor = db.execute(
            "INSERT INTO documents (filename, uploaded_by) VALUES (?, ?)",
            (filename, uploaded_by)
        )
        return cursor.lastrowid


def add_chunks(document_id, items):
    with get_db() as db:
        db.executemany(
            """INSERT INTO chunks
               (document_id, page_number, content, embedding)
               VALUES (?, ?, ?, ?)""",
            [
                (document_id, page, content, embedding)
                for page, content, embedding in items
            ]
        )


def get_all_chunks():
    with get_db() as db:
        rows = db.execute("""
            SELECT chunks.*, documents.filename
            FROM chunks
            JOIN documents ON documents.id = chunks.document_id
        """).fetchall()

    return [dict(row) for row in rows]


def create_chat(user_id):
    with get_db() as db:
        cursor = db.execute(
            "INSERT INTO chats (user_id) VALUES (?)", (user_id,)
        )
        return cursor.lastrowid


def save_message(chat_id, role, content):
    with get_db() as db:
        db.execute(
            "INSERT INTO messages (chat_id, role, content) VALUES (?, ?, ?)",
            (chat_id, role, content)
        )


def get_chat_messages(chat_id, user_id):
    with get_db() as db:
        chat = db.execute(
            "SELECT id FROM chats WHERE id = ? AND user_id = ?",
            (chat_id, user_id)
        ).fetchone()

        if not chat:
            return []

        rows = db.execute(
            "SELECT role, content, created_at FROM messages "
            "WHERE chat_id = ? ORDER BY id",
            (chat_id,)
        ).fetchall()

    return [dict(row) for row in rows]


def get_user_chats(user_id):
    with get_db() as db:
        rows = db.execute(
            "SELECT * FROM chats WHERE user_id = ? ORDER BY id DESC",
            (user_id,)
        ).fetchall()

    return [dict(row) for row in rows]


def get_stats():
    with get_db() as db:
        users = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        documents = db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        chunks = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        chats = db.execute("SELECT COUNT(*) FROM chats").fetchone()[0]
        images = db.execute("SELECT COUNT(*) FROM images").fetchone()[0]

    return {
        "users": users,
        "documents": documents,
        "chunks": chunks,
        "chats": chats,
        "images": images,
    }


def get_users():
    with get_db() as db:
        rows = db.execute(
            "SELECT id, username, role, created_at FROM users ORDER BY id"
        ).fetchall()

    return [dict(row) for row in rows]


def change_role(user_id, role):
    if role not in ("employee", "manager"):
        raise ValueError("Invalid role")

    with get_db() as db:
        user = db.execute(
            "SELECT username, role FROM users WHERE id = ?", (user_id,)
        ).fetchone()

        if not user or user["role"] == "admin":
            return False

        db.execute(
            "UPDATE users SET role = ? WHERE id = ?",
            (role, user_id)
        )

    return True


def delete_document(document_id):
    with get_db() as db:
        db.execute(
            "DELETE FROM documents WHERE id = ?",
            (document_id,)
        )


# ---------------- IMAGE MANAGEMENT ----------------

def add_image(
    original_filename,
    stored_filename,
    file_path,
    mime_type,
    description,
    embedding,
    uploaded_by
):
    with get_db() as db:
        cursor = db.execute("""
            INSERT INTO images (
                original_filename,
                stored_filename,
                file_path,
                mime_type,
                description,
                embedding,
                uploaded_by
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            original_filename,
            stored_filename,
            file_path,
            mime_type,
            description,
            embedding,
            uploaded_by
        ))

        return cursor.lastrowid


def get_all_images():
    with get_db() as db:
        rows = db.execute("""
            SELECT images.*, users.username AS uploader
            FROM images
            LEFT JOIN users ON users.id = images.uploaded_by
            ORDER BY images.uploaded_at DESC
        """).fetchall()

    return [dict(row) for row in rows]


def get_image_by_id(image_id):
    with get_db() as db:
        image = db.execute(
            "SELECT * FROM images WHERE id = ?",
            (image_id,)
        ).fetchone()

    return dict(image) if image else None


def delete_image(image_id):
    with get_db() as db:
        image = db.execute(
            "SELECT file_path FROM images WHERE id = ?",
            (image_id,)
        ).fetchone()

        if image:
            db.execute(
                "DELETE FROM images WHERE id = ?",
                (image_id,)
            )

    return dict(image) if image else None
