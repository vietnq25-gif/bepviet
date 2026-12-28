"""Supabase backend for the existing Bep Viet Streamlit app.

Keeps the db.py function interface used by app.py:
secret, init, register, login, user_role, cipher, add_order,
orders, update_order, points.

Requires Streamlit Secrets:
SUPABASE_URL = "https://....supabase.co"
SUPABASE_SECRET_KEY = "sb_secret_..."
SECRET_KEY = "... existing Fernet seed ..."

The Supabase secret key is server-only and bypasses RLS. Never expose it
in browser code, screenshots, logs, or GitHub source files.
"""

import base64
import hashlib
import hmac
import os
import time

import streamlit as st
from cryptography.fernet import Fernet
from supabase import create_client

import shop


def secret(key):
    """Read a value from Streamlit Community Cloud Secrets."""
    try:
        return st.secrets[key]
    except Exception:
        return None


@st.cache_resource
def _supabase_client():
    url = secret("SUPABASE_URL")
    key = secret("SUPABASE_SECRET_KEY")
    if not url or not key:
        raise RuntimeError(
            "Thiếu SUPABASE_URL hoặc SUPABASE_SECRET_KEY trong Streamlit Secrets."
        )
    return create_client(url, key)


def init():
    """Check that the compatibility tables exist and the backend can reach them."""
    try:
        _supabase_client().table("bv_app_users").select("username").limit(1).execute()
        _supabase_client().table("bv_app_orders").select("id").limit(1).execute()
    except Exception as exc:
        raise RuntimeError(
            "Không truy cập được bảng bv_app_users/bv_app_orders. "
            "Hãy chạy file bepviet_app_compat.sql trong Supabase và kiểm tra Secrets. "
            f"Chi tiết: {exc}"
        ) from exc


def _hash(password, salt_bytes):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 600_000).hex()


def register(user, password):
    user = (user or "").strip()
    if "~" in user:
        return "Tên đăng nhập không được chứa ký tự ~."
    if len(user) < 3 or len(password) < 8:
        return "Tên đăng nhập tối thiểu 3 ký tự, mật khẩu tối thiểu 8 ký tự."

    salt_bytes = os.urandom(16)
    row = {
        "username": user,
        "salt": salt_bytes.hex(),
        "password_hash": _hash(password, salt_bytes),
        "fails": 0,
        "locked_until": 0,
        "points": 0,
        "is_active": True,
    }
    try:
        _supabase_client().table("bv_app_users").insert(row).execute()
        return None
    except Exception as exc:
        message = str(exc).lower()
        if "23505" in message or "duplicate key" in message or "already exists" in message:
            return "Tên đăng nhập đã tồn tại."
        raise


def create_staff(actor, user, password):
    """Create a Staff account; only an existing Admin may perform this action."""
    if user_role(actor) != "admin":
        raise PermissionError("Chỉ Admin mới được tạo tài khoản nhân viên.")

    user = (user or "").strip()
    if len(user) < 3:
        return "Tên đăng nhập phải có ít nhất 3 ký tự."
    if len(password or "") < 8:
        return "Mật khẩu phải có ít nhất 8 ký tự."

    salt_bytes = os.urandom(16)
    row = {
        "username": user,
        "salt": salt_bytes.hex(),
        "password_hash": _hash(password, salt_bytes),
        "fails": 0,
        "locked_until": 0,
        "points": 0,
        "role": "staff",
        "is_active": True,
    }
    try:
        _supabase_client().table("bv_app_users").insert(row).execute()
        return None
    except Exception as exc:
        message = str(exc).lower()
        if "23505" in message or "duplicate key" in message or "already exists" in message:
            return "Tên đăng nhập đã tồn tại."
        raise


def login(user, password):
    user = (user or "").strip()
    response = (
        _supabase_client()
        .table("bv_app_users")
        .select("username,salt,password_hash,fails,locked_until,role,is_active")
        .eq("username", user)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if not rows:
        return "Sai tên đăng nhập hoặc mật khẩu."

    account = rows[0]
    now = time.time()
    if float(account.get("locked_until") or 0) > now:
        return "Sai quá nhiều lần. Thử lại sau 5 phút."

    try:
        salt_bytes = bytes.fromhex(account["salt"])
    except (TypeError, ValueError, KeyError):
        return "Thông tin tài khoản không hợp lệ. Vui lòng liên hệ quản trị viên."

    valid = hmac.compare_digest(
        account["password_hash"], _hash(password, salt_bytes)
    )
    if valid:
        if account.get("is_active") is False:
            return "Tài khoản đã bị khóa. Vui lòng liên hệ quản trị viên."
        _supabase_client().table("bv_app_users").update(
            {"fails": 0, "locked_until": 0}
        ).eq("username", user).execute()
        return None

    fails = int(account.get("fails") or 0) + 1
    _supabase_client().table("bv_app_users").update(
        {
            "fails": fails % 5,
            "locked_until": now + 300 if fails >= 5 else 0,
        }
    ).eq("username", user).execute()
    return "Sai tên đăng nhập hoặc mật khẩu."



def staff_accounts(actor):
    """List Staff accounts; only Admin may view this management list."""
    if user_role(actor) != "admin":
        raise PermissionError("Chỉ Admin mới được quản lý tài khoản nhân viên.")
    response = (
        _supabase_client()
        .table("bv_app_users")
        .select("username,is_active,created_at")
        .eq("role", "staff")
        .order("username")
        .execute()
    )
    return response.data or []


def set_staff_active(actor, username, is_active):
    """Enable or disable a Staff account; Admin-only and Staff-only target."""
    if user_role(actor) != "admin":
        raise PermissionError("Chỉ Admin mới được quản lý tài khoản nhân viên.")
    username = (username or "").strip()
    if not username:
        raise ValueError("Thiếu tên tài khoản nhân viên.")
    response = (
        _supabase_client()
        .table("bv_app_users")
        .update({"is_active": bool(is_active), "fails": 0, "locked_until": 0})
        .eq("username", username)
        .eq("role", "staff")
        .execute()
    )
    if not response.data:
        raise ValueError("Không tìm thấy tài khoản Staff.")


def reset_staff_password(actor, username, password):
    """Reset a Staff password without ever storing plaintext; Admin-only."""
    if user_role(actor) != "admin":
        raise PermissionError("Chỉ Admin mới được đặt lại mật khẩu nhân viên.")
    username = (username or "").strip()
    if len(password or "") < 8:
        raise ValueError("Mật khẩu mới phải có ít nhất 8 ký tự.")
    target = (
        _supabase_client()
        .table("bv_app_users")
        .select("username")
        .eq("username", username)
        .eq("role", "staff")
        .limit(1)
        .execute()
    )
    if not target.data:
        raise ValueError("Không tìm thấy tài khoản Staff.")
    salt_bytes = os.urandom(16)
    _supabase_client().table("bv_app_users").update({
        "salt": salt_bytes.hex(),
        "password_hash": _hash(password, salt_bytes),
        "fails": 0,
        "locked_until": 0,
    }).eq("username", username).eq("role", "staff").execute()


def user_role(user):
    """Return a validated role for an existing legacy account."""
    username = (user or "").strip()
    if not username:
        return "customer"

    response = (
        _supabase_client()
        .table("bv_app_users")
        .select("role")
        .eq("username", username)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if not rows:
        return "customer"

    role = str(rows[0].get("role") or "customer").lower()
    return role if role in {"admin", "staff", "customer"} else "customer"


def cipher():
    key = secret("SECRET_KEY")
    if not key:
        return None
    derived = hashlib.sha256(str(key).encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(derived))


def add_order(**order):
    payload = dict(order)
    account_number = str(payload.pop("account", "") or "")
    fernet = cipher()

    payload["acc_last4"] = account_number[-4:]
    payload["acc_enc"] = (
        fernet.encrypt(account_number.encode("utf-8")).decode("ascii")
        if fernet and account_number
        else None
    )

    response = _supabase_client().table("bv_app_orders").insert(payload).execute()
    if not response.data:
        raise RuntimeError("Supabase không trả về mã đơn hàng.")
    return response.data[0]["id"]


def orders(user=None, *, actor=None):
    """Customers see only their own orders; Admin/Staff may view all orders."""
    if actor:
        if user_role(actor) not in {"admin", "staff"}:
            raise PermissionError("Chỉ Admin hoặc Staff mới được xem toàn bộ đơn hàng.")
        privileged = True
    else:
        privileged = False
        if not (isinstance(user, str) and user.strip()):
            raise PermissionError("Bạn cần đăng nhập để xem đơn hàng.")

    query = _supabase_client().table("bv_app_orders").select("*").order("id", desc=True)
    if not privileged:
        query = query.eq("username", user.strip())
    response = query.execute()

    result = []
    for source in response.data or []:
        row = dict(source)
        row["paid"] = 1 if row.get("paid") else 0
        # app.py đang gọi Fernet.decrypt(acc_enc) với bytes như SQLite cũ.
        if row.get("acc_enc"):
            row["acc_enc"] = row["acc_enc"].encode("ascii")
        result.append(row)
    return result


def update_order(order_id, status, paid, *, actor=None):
    """Update an order only for a verified Admin or Staff account."""
    role = user_role(actor)
    if role not in {"admin", "staff"}:
        raise PermissionError("Chỉ Admin hoặc Staff mới được cập nhật đơn hàng.")

    allowed_statuses = {"Chờ xác nhận", "Đang chuẩn bị", "Đang giao", "Hoàn thành", "Đã hủy"}
    if status not in allowed_statuses:
        raise ValueError("Trạng thái đơn hàng không hợp lệ.")

    response = (
        _supabase_client()
        .table("bv_app_orders")
        .update(
            {"status": status, **({"paid": bool(paid)} if role == "admin" else {})}
        )
        .eq("id", int(order_id))
        .execute()
    )
    if not response.data:
        raise ValueError("Không tìm thấy đơn hàng để cập nhật.")


def points(user):
    response = (
        _supabase_client()
        .table("bv_app_users")
        .select("points")
        .eq("username", user)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return int(rows[0]["points"]) if rows else 0
    
def menu():
    """Lay thuc don tu Supabase."""

    client = _supabase_client()

    # Lay danh muc
    categories_response = (
        client.table("bv_categories")
        .select("id,name")
        .eq("is_active", True)
        .execute()
    )

    category_map = {
        str(row["id"]): row["name"]
        for row in (categories_response.data or [])
    }

    # Lay cac mon dang ban
    items_response = (
        client.table("bv_menu_items")
        .select(
            "name,category_id,price,calories,"
            "allergens,image_url,is_available"
        )
        .eq("is_available", True)
        .order("display_order")
        .execute()
    )

    result = {}

    for item in (items_response.data or []):
        allergens = item.get("allergens") or []

        result[item["name"]] = (
            category_map.get(
                str(item.get("category_id")), "Khác"
            ),
            int(round(float(item.get("price") or 0))),
            int(item.get("calories") or 0),
            ",".join(allergens),
            item.get("image_url") or ""
        )

    return result


def cancel_order(user, order_id):
    """Cancel the customer's own order while it is still pending."""
    response = (
        _supabase_client().table("bv_app_orders").update({"status": "Đã hủy"})
        .eq("id", int(order_id)).eq("username", user).eq("status", "Chờ xác nhận")
        .execute()
    )
    return bool(response.data)


def _require_admin_role(actor):
    if user_role(actor) != "admin":
        raise PermissionError("Chỉ Admin mới được thực hiện thao tác này.")


def settings():
    rows = (_supabase_client().table("bv_store_settings")
            .select("delivery_fee,min_order_amount,is_open,phone")
            .eq("id", 1).execute().data or [])
    if not rows:
        return dict(shop.DEFAULTS)
    row = rows[0]
    return {"delivery_fee": int(float(row["delivery_fee"] or 0)),
            "min_order_amount": int(float(row["min_order_amount"] or 0)),
            "is_open": bool(row["is_open"]), "phone": row["phone"] or ""}


def save_settings(actor, **values):
    _require_admin_role(actor)
    _supabase_client().table("bv_store_settings").update(values).eq("id", 1).execute()


def categories():
    rows = (_supabase_client().table("bv_categories").select("name")
            .eq("is_active", True).order("display_order").execute().data or [])
    return [r["name"] for r in rows]


def admin_menu(actor):
    """All dishes, including hidden ones."""
    _require_admin_role(actor)
    client = _supabase_client()
    names = {r["id"]: r["name"] for r in
             client.table("bv_categories").select("id,name").execute().data or []}
    rows = (client.table("bv_menu_items")
            .select("name,category_id,price,calories,allergens,image_url,is_available")
            .order("display_order").execute().data or [])
    return [{"name": r["name"], "category": names.get(r["category_id"], "Khác"),
             "price": int(float(r["price"])), "kcal": int(r["calories"] or 0),
             "allergens": r["allergens"] or [], "image": r["image_url"] or "",
             "available": bool(r["is_available"])} for r in rows]


def save_dish(actor, *, name, category, price, kcal, allergens, image, available, new):
    _require_admin_role(actor)
    name = name.strip()
    error = shop.check_dish(name, price, image)
    if error:
        return error
    client = _supabase_client()
    found = client.table("bv_categories").select("id").eq("name", category).execute().data
    row = {"category_id": found[0]["id"] if found else None, "price": price,
           "calories": kcal, "allergens": allergens, "image_url": image,
           "is_available": available}
    if not new:
        client.table("bv_menu_items").update(row).eq("name", name).execute()
        return None
    slug = shop.slugify(name)
    table = client.table("bv_menu_items")
    if (table.select("name").eq("name", name).execute().data
            or client.table("bv_menu_items").select("name").eq("slug", slug).execute().data):
        return "Món này đã có."
    client.table("bv_menu_items").insert(
        {**row, "name": name, "slug": slug, "display_order": 100}).execute()


def social_login(issuer, subject, label):
    """Find or create the customer account. Return (username, error)."""
    user = shop.social_username(issuer, subject, label)
    table = lambda: _supabase_client().table("bv_app_users")
    rows = table().select("is_active").eq("username", user).limit(1).execute().data
    if rows:
        if rows[0].get("is_active") is False:
            return None, "Tài khoản đã bị khóa."
        return user, None
    salt = os.urandom(16)
    table().insert({"username": user, "salt": salt.hex(),
                    "password_hash": _hash(os.urandom(32).hex(), salt)}).execute()
    return user, None
