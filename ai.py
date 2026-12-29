"""Menu advice from the Gemini API. Order questions never reach this module."""
import re

import requests

URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
RULES = """Bạn là trợ lý của quán Bếp Việt. Trả lời bằng tiếng Việt, tối đa 4 câu, không dùng markdown.
Chỉ tư vấn về món ăn và quán, dựa đúng vào dữ liệu dưới đây. Không bịa món, giá, khuyến mãi, giờ mở cửa.
Không hứa hoàn tiền, hủy hay sửa đơn. Nếu không biết thì nói không biết.
Dị ứng: chỉ nêu theo dữ liệu và khuyên khách hỏi lại quán để chắc chắn."""


def context(menu, store):
    dishes = "\n".join(
        f"- {name} ({cat}): {price}đ, {kcal} kcal, dị ứng khai báo: {allergy or 'không có'}"
        for name, (cat, price, kcal, allergy, _) in menu.items())
    status = "đang mở" if store["is_open"] else "đang đóng"
    return (f"{RULES}\n\nQuán {status}. Phí giao: {store['delivery_fee']}đ. "
            f"Đơn giao tối thiểu: {store['min_order_amount']}đ.\nThực đơn:\n{dishes}")


def ask(history, menu, store, key, model):
    """history: [(role, text)], last item is the question. Return None on any failure."""
    contents = [{"role": "user" if role == "user" else "model",
                 # hide phone or account numbers before text leaves the app
                 "parts": [{"text": re.sub(r"\d{8,}", "[số đã ẩn]", text[:500])}]}
                for role, text in history]
    try:
        response = requests.post(
            URL.format(model), headers={"x-goog-api-key": key}, timeout=20,
            json={"system_instruction": {"parts": [{"text": context(menu, store)}]},
                  "contents": contents})
        response.raise_for_status()
        parts = response.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts if not p.get("thought")).strip() or None
    except (requests.RequestException, KeyError, IndexError, ValueError):
        return None
