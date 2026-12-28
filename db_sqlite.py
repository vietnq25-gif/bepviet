"""SQLite backend with the same interface as db.py.

Enable with DB_BACKEND = "sqlite" in Streamlit secrets. Intended for local
runs and the class requirement: hosted files may be lost on reboot.
"""
import hmac
import os
import sqlite3
import time
from contextlib import closing

import shop
from db import _hash, cipher, secret

PATH = str(secret("SQLITE_PATH") or "bepviet.db")
STATUS = {"Chờ xác nhận", "Đang chuẩn bị", "Đang giao", "Hoàn thành", "Đã hủy"}
IMG = "https://images.unsplash.com/photo-{}?w=600&h=450&fit=crop&q=80"
# name, category, price, kcal, allergens, image id
MENU_SEED = [
    ("Phở bò tái", "Món chính", 55000, 450, "", "1582878826629-29b7ad1cdc43"),
    ("Burger bò phô mai", "Món chính", 69000, 650, "gluten,sữa", "1568901346375-23c9450c58cd"),
    ("Pizza Margherita", "Món chính", 99000, 800, "gluten,sữa", "1513104890138-7c749659a591"),
    ("Sushi tổng hợp", "Món chính", 119000, 500, "hải sản", "1579871494447-9811cf80d66c"),
    ("Salad bowl", "Healthy", 59000, 320, "", "1546069901-ba9599a7e63c"),
    ("Cà phê sữa đá", "Đồ uống", 29000, 180, "sữa", "1461023058943-07fcbe16d735"),
    ("Trà sữa trân châu", "Đồ uống", 39000, 380, "sữa", "1558857563-b371033873b8"),
    ("Nước cam ép", "Đồ uống", 35000, 120, "", "1621506289937-a8e4df240d0b"),
    ("Donut", "Tráng miệng", 25000, 300, "gluten,sữa,trứng", "1551024601-bec78aea704b"),
]
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    username TEXT PRIMARY KEY, salt TEXT NOT NULL, password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'customer' CHECK(role IN ('admin','staff','customer')),
    fails INTEGER NOT NULL DEFAULT 0, locked_until REAL NOT NULL DEFAULT 0,
    points INTEGER NOT NULL DEFAULT 0, is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT);
CREATE TABLE IF NOT EXISTS menu(
    name TEXT PRIMARY KEY, category TEXT, price INTEGER, kcal INTEGER,
    allergens TEXT, image TEXT, available INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS settings(
    id INTEGER PRIMARY KEY CHECK(id = 1), delivery_fee INTEGER NOT NULL DEFAULT 0,
    min_order_amount INTEGER NOT NULL DEFAULT 0, is_open INTEGER NOT NULL DEFAULT 1,
    phone TEXT NOT NULL DEFAULT '');
INSERT OR IGNORE INTO settings(id) VALUES(1);
CREATE TABLE IF NOT EXISTS orders(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL REFERENCES users(username),
    items TEXT, total INTEGER, method TEXT, phone TEXT, address TEXT, note TEXT,
    bank TEXT, holder TEXT, acc_last4 TEXT, acc_enc TEXT,
    paid INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'Chờ xác nhận',
    points_awarded INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def run(sql, params=()):
    """Run one statement; return (rows, lastrowid)."""
    with closing(sqlite3.connect(PATH)) as conn, conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()], cur.lastrowid


def _create(user, password, role):
    salt = os.urandom(16)
    try:
        run("INSERT INTO users(username,salt,password_hash,role,created_at)"
            " VALUES(?,?,?,?,CURRENT_TIMESTAMP)",
            (user, salt.hex(), _hash(password, salt), role))
    except sqlite3.IntegrityError:
        return "Tên đăng nhập đã tồn tại."


def init():
    with closing(sqlite3.connect(PATH)) as conn:
        conn.executescript(SCHEMA)
        # upgrade database files created by the previous version
        columns = {c[1] for c in conn.execute("PRAGMA table_info(users)")}
        if "is_active" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1")
        if "created_at" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN created_at TEXT")
    if "available" not in {c["name"] for c in run("PRAGMA table_info(menu)")[0]}:
        run("ALTER TABLE menu ADD COLUMN available INTEGER NOT NULL DEFAULT 1")
    if not run("SELECT 1 FROM menu LIMIT 1")[0]:
        for *row, image in MENU_SEED:
            run("INSERT OR IGNORE INTO menu(name,category,price,kcal,allergens,image) VALUES(?,?,?,?,?,?)", (*row, IMG.format(image)))
    password = secret("ADMIN_PASSWORD")
    if password and not run("SELECT 1 FROM users WHERE role='admin'")[0]:
        _create("admin", str(password), "admin")


def menu():
    return {r["name"]: (r["category"], r["price"], r["kcal"], r["allergens"], r["image"])
            for r in run("SELECT * FROM menu WHERE available=1")[0]}


def register(user, password):
    user = (user or "").strip()
    if "~" in user:
        return "Tên đăng nhập không được chứa ký tự ~."
    if len(user) < 3 or len(password or "") < 8:
        return "Tên đăng nhập tối thiểu 3 ký tự, mật khẩu tối thiểu 8 ký tự."
    return _create(user, password, "customer")


def create_staff(actor, user, password):
    if user_role(actor) != "admin":
        raise PermissionError("Chỉ Admin mới được tạo tài khoản nhân viên.")
    user = (user or "").strip()
    if len(user) < 3 or len(password or "") < 8:
        return "Tên đăng nhập tối thiểu 3 ký tự, mật khẩu tối thiểu 8 ký tự."
    return _create(user, password, "staff")


def login(user, password):
    user = (user or "").strip()
    rows = run("SELECT * FROM users WHERE username=?", (user,))[0]
    if not rows:
        return "Sai tên đăng nhập hoặc mật khẩu."
    account, now = rows[0], time.time()
    if account["locked_until"] > now:
        return "Sai quá nhiều lần. Thử lại sau 5 phút."
    if hmac.compare_digest(account["password_hash"],
                           _hash(password, bytes.fromhex(account["salt"]))):
        if not account["is_active"]:
            return "Tài khoản đã bị khóa. Vui lòng liên hệ quản trị viên."
        run("UPDATE users SET fails=0, locked_until=0 WHERE username=?", (user,))
        return None
    fails = account["fails"] + 1
    run("UPDATE users SET fails=?, locked_until=? WHERE username=?",
        (fails % 5, now + 300 if fails >= 5 else 0, user))
    return "Sai tên đăng nhập hoặc mật khẩu."


def _require_admin(actor):
    if user_role(actor) != "admin":
        raise PermissionError("Chỉ Admin mới được quản lý tài khoản nhân viên.")


def _require_staff(username):
    username = (username or "").strip()
    if not run("SELECT 1 FROM users WHERE username=? AND role='staff'", (username,))[0]:
        raise ValueError("Không tìm thấy tài khoản Staff.")
    return username


def staff_accounts(actor):
    _require_admin(actor)
    rows = run("SELECT username,is_active,created_at FROM users"
               " WHERE role='staff' ORDER BY username")[0]
    return [{**r, "is_active": bool(r["is_active"])} for r in rows]


def set_staff_active(actor, username, is_active):
    _require_admin(actor)
    run("UPDATE users SET is_active=?, fails=0, locked_until=0 WHERE username=?",
        (int(bool(is_active)), _require_staff(username)))


def reset_staff_password(actor, username, password):
    _require_admin(actor)
    if len(password or "") < 8:
        raise ValueError("Mật khẩu mới phải có ít nhất 8 ký tự.")
    username, salt = _require_staff(username), os.urandom(16)
    run("UPDATE users SET salt=?, password_hash=?, fails=0, locked_until=0 WHERE username=?",
        (salt.hex(), _hash(password, salt), username))


def user_role(user):
    rows = run("SELECT role FROM users WHERE username=?", ((user or "").strip(),))[0]
    return rows[0]["role"] if rows else "customer"


def add_order(*, username, items, total, method, phone, address, note,
              bank="", holder="", account=""):
    fernet = cipher()
    encrypted = fernet.encrypt(account.encode()).decode() if fernet and account else None
    return run(
        "INSERT INTO orders(username,items,total,method,phone,address,note,bank,holder,"
        "acc_last4,acc_enc) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (username, items, total, method, phone, address, note, bank or "", holder,
         account[-4:], encrypted))[1]


def orders(user=None, *, actor=None):
    if actor:
        if user_role(actor) not in {"admin", "staff"}:
            raise PermissionError("Chỉ Admin hoặc Staff mới được xem toàn bộ đơn hàng.")
        rows = run("SELECT * FROM orders ORDER BY id DESC")[0]
    elif user and user.strip():
        rows = run("SELECT * FROM orders WHERE username=? ORDER BY id DESC", (user.strip(),))[0]
    else:
        raise PermissionError("Bạn cần đăng nhập để xem đơn hàng.")
    for row in rows:
        if row["acc_enc"]:
            row["acc_enc"] = row["acc_enc"].encode()
    return rows


def update_order(order_id, status, paid, *, actor=None):
    role = user_role(actor)
    if role not in {"admin", "staff"}:
        raise PermissionError("Chỉ Admin hoặc Staff mới được cập nhật đơn hàng.")
    if status not in STATUS:
        raise ValueError("Trạng thái đơn hàng không hợp lệ.")
    with closing(sqlite3.connect(PATH)) as conn, conn:
        conn.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
        if role == "admin":
            conn.execute("UPDATE orders SET paid=? WHERE id=?", (int(paid), order_id))
        if status == "Hoàn thành":  # award once, in the same transaction
            conn.execute(
                "UPDATE users SET points = points + (SELECT total / 10000 FROM orders WHERE id=?)"
                " WHERE username = (SELECT username FROM orders WHERE id=? AND points_awarded=0)",
                (order_id, order_id))
            conn.execute("UPDATE orders SET points_awarded=1 WHERE id=?", (order_id,))


def points(user):
    rows = run("SELECT points FROM users WHERE username=?", (user,))[0]
    return rows[0]["points"] if rows else 0


def cancel_order(user, order_id):
    with closing(sqlite3.connect(PATH)) as conn, conn:
        return conn.execute(
            "UPDATE orders SET status='Đã hủy' WHERE id=? AND username=? AND status='Chờ xác nhận'",
            (order_id, user)).rowcount == 1


def settings():
    row = run("SELECT delivery_fee,min_order_amount,is_open,phone FROM settings WHERE id=1")[0][0]
    return {**row, "is_open": bool(row["is_open"])}


def save_settings(actor, *, delivery_fee, min_order_amount, is_open, phone):
    _require_admin(actor)
    run("UPDATE settings SET delivery_fee=?, min_order_amount=?, is_open=?, phone=? WHERE id=1",
        (delivery_fee, min_order_amount, int(is_open), phone))


def categories():
    return ["Món chính", "Món nước", "Món chay", "Đồ uống", "Ăn vặt", "Tráng miệng", "Healthy"]


def admin_menu(actor):
    _require_admin(actor)
    return [{**r, "allergens": [a for a in r["allergens"].split(",") if a],
             "available": bool(r["available"])} for r in run("SELECT * FROM menu")[0]]


def save_dish(actor, *, name, category, price, kcal, allergens, image, available, new):
    _require_admin(actor)
    name = name.strip()
    error = shop.check_dish(name, price, image)
    if error:
        return error
    values = (category, price, kcal, ",".join(allergens), image, int(available), name)
    if not new:
        run("UPDATE menu SET category=?,price=?,kcal=?,allergens=?,image=?,available=?"
            " WHERE name=?", values)
        return None
    try:
        run("INSERT INTO menu(category,price,kcal,allergens,image,available,name)"
            " VALUES(?,?,?,?,?,?,?)", values)
    except sqlite3.IntegrityError:
        return "Món này đã có."


def social_login(issuer, subject, label):
    user = shop.social_username(issuer, subject, label)
    rows = run("SELECT is_active FROM users WHERE username=?", (user,))[0]
    if rows:
        return (user, None) if rows[0]["is_active"] else (None, "Tài khoản đã bị khóa.")
    _create(user, os.urandom(32).hex(), "customer")
    return user, None
