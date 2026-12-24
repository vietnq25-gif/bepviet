"""Database (SQLite) + bảo mật."""
import base64, hashlib, hmac, os, sqlite3, time
from contextlib import contextmanager
import streamlit as st
from cryptography.fernet import Fernet

DB = "bepviet.db"

def secret(key):
    try:
        return st.secrets[key]
    except Exception:
        return None

@contextmanager
def conn():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()

def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          username TEXT PRIMARY KEY, salt BLOB, pw BLOB,
          fails INTEGER DEFAULT 0, locked REAL DEFAULT 0, points INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS orders(
          id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, items TEXT,
          total INTEGER, method TEXT, phone TEXT, address TEXT, note TEXT,
          bank TEXT, holder TEXT, acc_last4 TEXT, acc_enc BLOB,
          paid INTEGER DEFAULT 0, status TEXT DEFAULT 'Chờ xác nhận',
          created TEXT DEFAULT (datetime('now','+7 hours')));
        """)

def _hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 600_000)

def register(user, pw):
    if len(user) < 3 or len(pw) < 8:
        return "Tên đăng nhập tối thiểu 3 ký tự, mật khẩu tối thiểu 8 ký tự."
    salt = os.urandom(16)
    try:
        with conn() as c:
            c.execute("INSERT INTO users(username,salt,pw) VALUES(?,?,?)", (user, salt, _hash(pw, salt)))
    except sqlite3.IntegrityError:
        return "Tên đăng nhập đã tồn tại."

def login(user, pw):
    with conn() as c:
        u = c.execute("SELECT * FROM users WHERE username=?", (user,)).fetchone()
        if u and u["locked"] > time.time():
            return "Sai quá nhiều lần. Thử lại sau 5 phút."
        if u and hmac.compare_digest(u["pw"], _hash(pw, u["salt"])):
            c.execute("UPDATE users SET fails=0 WHERE username=?", (user,))
            return None
        if u:
            fails = u["fails"] + 1
            c.execute("UPDATE users SET fails=?, locked=? WHERE username=?",
                      (fails % 5, time.time() + 300 if fails >= 5 else 0, user))
    return "Sai tên đăng nhập hoặc mật khẩu."

def cipher():
    k = secret("SECRET_KEY")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(k.encode()).digest())) if k else None

def add_order(**o):
    acc = o.pop("account", "")
    f = cipher()
    o["acc_last4"] = acc[-4:]
    o["acc_enc"] = f.encrypt(acc.encode()) if f and acc else None
    with conn() as c:
        cur = c.execute(f"INSERT INTO orders({','.join(o)}) VALUES({','.join('?' * len(o))})", list(o.values()))
        return cur.lastrowid

def orders(user=None):
    with conn() as c:
        q = "SELECT * FROM orders" + (" WHERE username=?" if user else "") + " ORDER BY id DESC"
        return [dict(r) for r in c.execute(q, (user,) if user else ())]

def update_order(oid, status, paid):
    with conn() as c:
        old = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        c.execute("UPDATE orders SET status=?, paid=? WHERE id=?", (status, int(paid), oid))
        if status == "Hoàn thành" and old["status"] != "Hoàn thành":
            c.execute("UPDATE users SET points=points+? WHERE username=?", (old["total"] // 10000, old["username"]))

def points(user):
    with conn() as c:
        return c.execute("SELECT points FROM users WHERE username=?", (user,)).fetchone()[0]
