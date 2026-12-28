"""Rule-based assistant: order, refund and menu questions.

Read-only: it never cancels orders or moves money. `orders` must contain
only the signed-in customer's orders, newest first.
"""
import re
import requests
import unicodedata


def plain(text):
    """Lowercase without Vietnamese accents, so "hoan tien" also matches."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


def money(x):
    return f"{x:,}đ".replace(",", ".")


def has(pattern, q):
    return re.search(rf"\b(?:{pattern})\b", q) is not None


HELP = ("Mình trả lời được về: trạng thái đơn (vd: BV12), hoàn tiền, hủy đơn, thanh toán, "
        "đổi địa chỉ, thiếu/sai món, điểm thưởng, thực đơn và ngân sách (vd: 50k).")
LOGIN = "Bạn đăng nhập ở thanh bên để mình xem đơn nhé."


def paid_text(o):
    if o["paid"]:
        return "quán đã xác nhận nhận tiền"
    return "quán chưa xác nhận nhận tiền"


def refund(o, contact):
    code = f"Đơn BV{o['id']}"
    if not o["paid"]:
        return (f"{code} ({o['status']}): {paid_text(o)}. Nếu bạn đã chuyển khoản, "
                f"hãy giữ biên lai và {contact} để đối soát trước khi hoàn tiền.")
    last4 = o.get("acc_last4")
    account = f"tài khoản {o.get('bank', '')} đuôi {last4}" if last4 else "tài khoản bạn cung cấp"
    if o["status"] == "Đã hủy":
        return (f"{code} đã hủy và đã thanh toán {money(o['total'])}. Quán hoàn tiền thủ công "
                f"vào {account}. Nếu chưa nhận được, hãy {contact}.")
    return (f"{code} đã thanh toán và đang ở trạng thái '{o['status']}'. Muốn hoàn tiền, "
            f"hãy {contact}; quán sẽ xem xét trước khi hoàn vào {account}.")


def cancel(o, contact):
    code = f"Đơn BV{o['id']}"
    if o["status"] == "Đã hủy":
        return f"{code} đã được hủy rồi."
    if o["status"] == "Chờ xác nhận":
        return f"{code} chưa được xác nhận. Bạn vào mục 'Đơn của tôi' để tự hủy."
    return f"{code} đang ở trạng thái '{o['status']}' nên có thể không hủy được. Hãy {contact}."


def order_reply(q, orders, points, contact):
    """Return an answer for order-related questions, else None."""
    # Food recommendations are never order lookups; route them to the AI handler.
    is_recommendation = has("gioi thieu|goi y|tu van|nen an|mon nao|dang thu|mon gi ngon", q)
    if is_recommendation:
        return None

    code = re.search(r"\bbv\s*#?(\d+)", q)
    is_refund = has("hoan tien|hoan lai|tra lai tien|refund", q)
    is_cancel = has("huy", q)
    # "gioi thieu" (recommendation request) must not be mistaken for "thieu mon".
    q_problem = re.sub(r"\bgioi thieu\b", "", q)
    is_problem = has("thieu|sai mon|nham mon|nguoi lanh|bi hong|bi do|khieu nai|phan anh", q_problem)
    is_change = has("doi (?:dia chi|so dien thoai|sdt|mon)|sua don|them mon vao don", q)
    is_paid = has("thanh toan|chuyen khoan|tien", q) and has("chua|roi|da nhan|nhan duoc", q)
    is_points = has("diem", q)
    is_history = has("lich su|cac don|nhung don|may don|don cu", q)
    q_no_menu = q.replace("thuc don", "")
    is_order = code or has("don|giao|ship", q_no_menu)

    if not any([is_refund, is_cancel, is_problem, is_change, is_paid, is_points,
                is_history, is_order]):
        return None
    if orders is None:
        return LOGIN
    if is_points:
        return f"Bạn đang có {points} điểm. Điểm được cộng khi đơn hoàn thành."
    if not orders:
        return "Bạn chưa có đơn nào."

    order = orders[0]
    if code:
        order = next((o for o in orders if o["id"] == int(code[1])), None)
        if not order:
            return f"Mình không thấy đơn BV{code[1]} trong tài khoản của bạn."

    if is_refund:
        if not code:  # prefer a paid order that was cancelled
            order = next((o for o in orders if o["paid"] and o["status"] == "Đã hủy"), order)
        return refund(order, contact)
    if is_cancel:
        return cancel(order, contact)
    if is_problem:
        return (f"Xin lỗi bạn. Hãy chụp ảnh món, ghi mã BV{order['id']} và {contact} "
                "để quán xử lý.")
    if is_change:
        return f"Chatbot không sửa được đơn. Hãy {contact} và đọc mã BV{order['id']}."
    if is_paid:
        return f"Đơn BV{order['id']} ({money(order['total'])}): {paid_text(order)}."
    if is_history:
        return "Đơn gần đây:\n" + "\n".join(
            f"BV{o['id']}: {money(o['total'])}, {o['status']}" for o in orders[:5])
    return (f"Đơn BV{order['id']}: {order['status']}.\nMón: {order['items']}.\n"
            f"Tổng: {money(order['total'])}, {paid_text(order)}.")


def reply(question, menu, orders=None, points=0, phone=None, api_key=None, model="gemini-3.8-flash"):
    """orders=None means the visitor is not signed in."""
    q = plain(question)
    contact = f"gọi quán qua số {phone}" if phone else "liên hệ trực tiếp với quán"

    answer = order_reply(q, orders, points, contact)
    if answer:
        return answer

    for name, (_, price, kcal, allergens, _) in menu.items():
        if plain(name) in q:
            return f"{name}: {money(price)}, {kcal} kcal. Dị ứng: {allergens or 'chưa ghi nhận'}."
    budget = re.search(r"(\d+)\s*(k|nghin|ngan)\b", q)
    if budget:
        ok = [n for n, v in menu.items() if v[1] <= int(budget[1]) * 1000]
        return "Vừa túi tiền: " + (", ".join(ok) or "chưa có món nào")
    # Recommendation questions should reach Gemini instead of the static menu listing.
    is_recommendation = has("goi y|tu van|nen an|mon nao ngon|mon nao dang thu|gioi thieu", q)
    if has("thuc don|menu", q) and not is_recommendation:
        return "Quán đang bán: " + ", ".join(menu) + "."
    if has("healthy|giam can|it calo", q):
        return "Ít calo nhất: " + ", ".join(sorted(menu, key=lambda n: menu[n][2])[:3])
    if has("thanh toan|chuyen khoan|qr|cod|tien mat", q):
        return "Quán nhận VietQR, chuyển khoản, COD và trả tại quầy."

    # Keep account/order questions local. Only general food and service questions
    # are sent to Gemini, with public menu facts and no customer/order data.
    if api_key:
        menu_context = [
            {
                "name": name,
                "category": values[0],
                "price_vnd": values[1],
                "calories": values[2],
                "allergens": values[3] or "Chưa ghi nhận",
            }
            for name, values in menu.items()
        ]
        prompt = (
            "Bạn là trợ lý chăm sóc khách hàng của nhà hàng Bếp Việt. "
            "Trả lời bằng tiếng Việt, thân thiện, ngắn gọn và rõ ràng. "
            "Chỉ khẳng định giá, calo, thành phần và dị ứng khi có trong dữ liệu thực đơn. "
            "Không tự bịa món, giá, khuyến mãi, thời gian giao hàng hoặc chính sách. "
            "Nếu thiếu dữ liệu, nói rõ chưa có thông tin và hướng dẫn liên hệ quán. "
            "Không yêu cầu mật khẩu, OTP, số thẻ hoặc thông tin tài khoản ngân hàng. "
            "Không tự hủy đơn, sửa đơn, xác nhận thanh toán hay hứa hoàn tiền. "
            "Câu hỏi về đơn hàng đã được xử lý an toàn ở lớp hệ thống trước đó.\n\n"
            f"Thực đơn hiện có (JSON): {menu_context}\n\n"
            f"Câu hỏi khách hàng: {question}"
        )
        try:
            response = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": str(api_key), "Content-Type": "application/json"},
                json={
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.35, "maxOutputTokens": 600},
                },
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
            answer = payload["candidates"][0]["content"]["parts"][0]["text"].strip()
            if answer:
                return answer[:4000]
        except requests.HTTPError as exc:
            # Show a safe diagnostic to the user; never include request headers or API key.
            status = exc.response.status_code if exc.response is not None else "không xác định"
            detail = ""
            if exc.response is not None:
                try:
                    error_data = exc.response.json()
                    detail = error_data.get("error", {}).get("message", "")
                except (ValueError, AttributeError):
                    detail = ""
            safe_detail = re.sub(r"(AIza[0-9A-Za-z_-]{20,})", "[đã ẩn]", detail)[:300]
            print(f"Gemini API HTTP error: {status}; {safe_detail}")
            if safe_detail:
                return (f"Gemini API trả về HTTP {status}: {safe_detail}. "
                        "Thông báo này giúp xác định lỗi model, quyền API hoặc cấu hình dự án.")
            return (f"Gemini API trả về HTTP {status} nhưng không có nội dung chi tiết. "
                    "Hãy kiểm tra Logs của ứng dụng để xem phản hồi từ Google.")
        except (requests.RequestException, KeyError, IndexError, TypeError, ValueError) as exc:
            print(f"Gemini API error: {type(exc).__name__}: {str(exc)[:300]}")
            return ("Trợ lý AI đang gặp lỗi kết nối hoặc dữ liệu phản hồi. "
                    "Bạn thử lại sau ít phút; nếu vẫn lỗi, hãy gửi Logs cho quản trị viên.")
    return HELP
