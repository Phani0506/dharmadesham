import json
import sqlite3
import uuid
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
DB_FILE = BACKEND_DIR / "chats.db"

def get_connection():
    return sqlite3.connect(DB_FILE)

def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS chats (
            id TEXT PRIMARY KEY,
            title TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Add text_type column if it doesn't exist
    try:
        c.execute("ALTER TABLE chats ADD COLUMN text_type TEXT DEFAULT 'GITA'")
    except sqlite3.OperationalError:
        pass # Column already exists
        
    c.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id TEXT,
            role TEXT,
            content TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (chat_id) REFERENCES chats (id)
        )
    ''')
    
    # Add metadata_json column for Phase 1 structured grounding metadata
    try:
        c.execute("ALTER TABLE messages ADD COLUMN metadata_json TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass # Column already exists
        
    conn.commit()
    conn.close()

def create_chat(title="New Chat", text_type="GITA"):
    conn = get_connection()
    c = conn.cursor()
    chat_id = str(uuid.uuid4())
    c.execute("INSERT INTO chats (id, title, text_type) VALUES (?, ?, ?)", (chat_id, title, text_type))
    conn.commit()
    conn.close()
    return chat_id

def get_chats():
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT id, title, text_type, created_at, updated_at FROM chats ORDER BY updated_at DESC")
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_chat(chat_id: str):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT id, title, text_type, created_at, updated_at FROM chats WHERE id = ?", (chat_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

def get_messages(chat_id: str):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT role, content, metadata_json, created_at FROM messages WHERE chat_id = ? ORDER BY created_at ASC", (chat_id,))
    rows = c.fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        raw_meta = d.pop("metadata_json", None)
        d["metadata"] = json.loads(raw_meta) if raw_meta else None
        result.append(d)
    return result

def add_message(chat_id: str, role: str, content: str, metadata: dict = None):
    conn = get_connection()
    c = conn.cursor()
    metadata_json = json.dumps(metadata) if metadata else None
    c.execute("INSERT INTO messages (chat_id, role, content, metadata_json) VALUES (?, ?, ?, ?)", (chat_id, role, content, metadata_json))
    c.execute("UPDATE chats SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (chat_id,))
    
    if role == 'user':
        c.execute("SELECT title, (SELECT count(*) FROM messages WHERE chat_id = ?) as msg_count FROM chats WHERE id = ?", (chat_id, chat_id))
        row = c.fetchone()
        if row and row[0] == "New Chat" and row[1] <= 2:
            new_title = (content[:30] + '...') if len(content) > 30 else content
            c.execute("UPDATE chats SET title = ? WHERE id = ?", (new_title, chat_id))
            
    conn.commit()
    conn.close()
