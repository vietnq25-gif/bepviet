"""Store rules shared by the UI and both database backends."""
import re
import unicodedata

DEFAULTS = {"delivery_fee": 0, "min_order_amount": 0, "is_open": True, "phone": ""}
ALLERGENS = ["gluten", "sữa", "hải sản", "trứng"]


def delivery_charge(subtotal, delivery, settings):
    """Return (fee, error message or None)."""
    if not settings["is_open"]:
        return 0, "Quán đang đóng cửa, vui lòng quay lại sau."
    if not delivery:
        return 0, None
    minimum = settings["min_order_amount"]
    if subtotal < minimum:
        return 0, "Đơn giao hàng tối thiểu " + f"{minimum:,}đ.".replace(",", ".")
    return settings["delivery_fee"], None


def check_dish(name, price, image):
    if not name.strip():
        return "Nhập tên món."
    if price <= 0:
        return "Giá phải lớn hơn 0."
    if not image.startswith("https://"):
        return "Link ảnh phải bắt đầu bằng https://"


def slugify(name):
    text = unicodedata.normalize("NFD", name.lower().replace("đ", "d"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")
