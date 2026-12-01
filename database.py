"""SQLite storage. Chats are tied to an anonymous random session id, never to a name or account."""
import sqlite3
import time
import uuid
from datetime import date
import config as cfg


def _conn():
    c = sqlite3.connect(cfg.DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY, sid TEXT, title TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS msgs(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT, role TEXT, content TEXT, ts REAL);
        CREATE TABLE IF NOT EXISTS usage(day TEXT PRIMARY KEY, n INTEGER);
        CREATE INDEX IF NOT EXISTS i_chats ON chats(sid);
        CREATE INDEX IF NOT EXISTS i_msgs ON msgs(chat_id);
        """)


def purge(days):
    cutoff = time.time() - days * 86400
    with _conn() as c:
        c.execute("DELETE FROM msgs WHERE chat_id IN (SELECT id FROM chats WHERE created < ?)", (cutoff,))
        c.execute("DELETE FROM chats WHERE created < ?", (cutoff,))


def new_chat(sid, title):
    cid = uuid.uuid4().hex
    with _conn() as c:
        c.execute("INSERT INTO chats VALUES(?,?,?,?)", (cid, sid, title, time.time()))
    return cid


def list_chats(sid):
    with _conn() as c:
        return c.execute("SELECT id, title FROM chats WHERE sid=? ORDER BY created DESC LIMIT 30", (sid,)).fetchall()


def load(cid):
    with _conn() as c:
        rows = c.execute("SELECT role, content FROM msgs WHERE chat_id=? ORDER BY id", (cid,)).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in rows]


def add_msg(cid, role, content):
    with _conn() as c:
        c.execute("INSERT INTO msgs(chat_id, role, content, ts) VALUES(?,?,?,?)", (cid, role, content, time.time()))


def pop_last(cid):
    with _conn() as c:
        c.execute("DELETE FROM msgs WHERE id=(SELECT MAX(id) FROM msgs WHERE chat_id=?)", (cid,))


def clear_msgs(cid):
    with _conn() as c:
        c.execute("DELETE FROM msgs WHERE chat_id=?", (cid,))


def delete_chat(cid):
    with _conn() as c:
        c.execute("DELETE FROM msgs WHERE chat_id=?", (cid,))
        c.execute("DELETE FROM chats WHERE id=?", (cid,))


def usage_today():
    with _conn() as c:
        r = c.execute("SELECT n FROM usage WHERE day=?", (str(date.today()),)).fetchone()
    return r["n"] if r else 0


def bump_usage():
    d = str(date.today())
    with _conn() as c:
        c.execute("INSERT INTO usage VALUES(?,1) ON CONFLICT(day) DO UPDATE SET n=n+1", (d,))
