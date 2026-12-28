import random, re
from urllib.parse import quote
import pandas as pd
import requests
import streamlit as st
import chatbot
import db
import shop

if db.secret("DB_BACKEND") == "sqlite":
    import db_sqlite as db

OWNER = {
    "bank": str(db.secret("BANK_CODE") or "").strip(),
    "display": str(db.secret("BANK_DISPLAY_NAME") or "").strip(),
    "name": str(db.secret("BANK_ACCOUNT_NAME") or "").strip(),
    "acc": str(db.secret("BANK_ACCOUNT_NUMBER") or "").strip(),
}
IMG = "https://images.unsplash.com/photo-{}?w=600&h=450&fit=crop&q=80"
 # Thuc don se duoc tai tu Supabase
MENU = {}
BANKS = ["Vietcombank", "VietinBank", "BIDV", "Agribank", "Techcombank", "MB Bank", "ACB", "VPBank",
         "TPBank", "Sacombank", "HDBank", "VIB", "SHB", "SeABank", "OCB", "MSB", "Eximbank",
         "LPBank", "Nam A Bank", "ABBANK", "PVcomBank", "BaoVietBank", "VietABank", "Bac A Bank",
         "KienlongBank", "NCB", "PGBank", "Saigonbank", "VietBank", "BVBank", "SCB", "DongA Bank",
         "Shinhan", "Woori", "UOB", "HSBC", "Standard Chartered", "CIMB", "Public Bank", "Hong Leong"]
STATUS = ["Chờ xác nhận", "Đang chuẩn bị", "Đang giao", "Hoàn thành", "Đã hủy"]
money = lambda x: f"{x:,}đ".replace(",", ".")

@st.cache_data(ttl=86400)
def bank_list():
    try:
        data = requests.get("https://api.vietqr.io/v2/banks", timeout=5).json()["data"]
        return sorted(b["shortName"] for b in data)
    except Exception:
        return BANKS

def qr_url(amount, info):
    return (f"https://img.vietqr.io/image/{OWNER['bank']}-{OWNER['acc']}-compact2.png"
            f"?amount={amount}&addInfo={quote(info)}&accountName={quote(OWNER['name'])}")

def show_qr(oid, total):
    a, b = st.columns([1, 1])
    a.image(qr_url(total, f"BV{oid}"), width=320)
    b.markdown(f"**{OWNER['display']}**\n\nChủ TK: **{OWNER['name']}**\n\nSố TK:")
    b.code(OWNER["acc"], language=None)
    b.markdown(f"Số tiền: **{money(total)}**\n\nNội dung: **BV{oid}**")
    b.caption("Quét bằng app ngân hàng, MoMo hoặc ZaloPay. Quán xác nhận sau khi nhận tiền.")

def add(name):
    st.session_state.cart[name] = min(st.session_state.cart.get(name, 0) + 1, 20)
    st.toast(f"Đã thêm {name}")


def card(name, col, key):
    cat, price, kcal, allergy, img = MENU[name]

    with col.container(border=True):
        st.image(img, use_container_width=True)

        st.markdown(
            f"**{name}**  \n:red[**{money(price)}**] · {kcal} kcal"
        )

        st.caption(
            f"Có: {allergy}"
            if allergy
            else "Không chứa dị ứng phổ biến đã khai báo"
        )

        st.button(
            "Thêm vào giỏ",
            key=key + name,
            on_click=add,
            args=(name,),
            use_container_width=True
        )


def grid(names, key):
    for i in range(0, len(names), 3):
        for n, col in zip(names[i:i + 3], st.columns(3)):
            card(n, col, key)

def page_menu():
    st.markdown("<div class='hero'><h1>Đói chưa?<br>Bếp đỏ lửa rồi.</h1>"
                "<p>Món nóng, nước mát, quét QR là xong.</p></div>", unsafe_allow_html=True)
    with st.expander("🎲 Hôm nay ăn gì? Chọn theo túi tiền"):
        budget = st.slider("Ngân sách", 60000, 300000, 100000, 10000, format="%dđ")
        if st.button("Quay combo"):
            avoid = set(st.session_state.get("avoid", []))
            ok = [n for n, v in MENU.items() if not avoid & set(v[3].split(","))]
            combos = [(f, d) for f in ok for d in ok if MENU[f][0] in ("Món chính", "Healthy")
                      and MENU[d][0] == "Đồ uống" and MENU[f][1] + MENU[d][1] <= budget]
            st.session_state.combo = random.choice(combos) if combos else ()
        combo = st.session_state.get("combo")
        if combo:
            grid([n for n in combo if n in MENU], "spin")
        elif combo == ():
            st.info("Chưa có combo phù hợp. Hãy tăng ngân sách hoặc bớt lọc dị ứng.")
    a, b, c = st.columns(3)
    q = a.text_input("Tìm món")
    cat = b.selectbox("Loại", ["Tất cả"] + sorted({v[0] for v in MENU.values()}))
    avoid = set(c.multiselect("Tránh dị ứng", ["gluten", "sữa", "hải sản", "trứng"], key="avoid"))
    grid([n for n, v in MENU.items() if q.lower() in n.lower() and cat in ("Tất cả", v[0])
          and not avoid & set(v[3].split(","))], "menu")

def page_cart():
    st.header("Giỏ hàng")
    last = st.session_state.get("last")
    if last:
        st.success(f"Đã đặt đơn BV{last[0]}")
        if last[2]:
            show_qr(last[0], last[1])
    cart = st.session_state.cart
    if not cart:
        return st.info("Giỏ đang trống. Vào Thực đơn để chọn món.")
    for n in list(cart):
        a, b, c = st.columns([3, 1, 1])
        a.write(f"**{n}** ({money(MENU[n][1])})")
        cart[n] = b.number_input("SL", 0, 20, cart[n], key=f"q_{n}_{cart[n]}", label_visibility="collapsed")
        c.write(money(MENU[n][1] * cart[n]))
        if cart[n] == 0:
            del cart[n]
            st.rerun()
    subtotal = sum(MENU[n][1] * q for n, q in cart.items())
    delivery = st.radio("Nhận hàng", ["Giao tận nơi", "Tại quán"], horizontal=True) == "Giao tận nơi"
    store = db.settings()
    fee, blocked = shop.delivery_charge(subtotal, delivery, store)
    total = subtotal + fee
    if fee:
        st.write(f"Tạm tính: {money(subtotal)} · Phí giao: {money(fee)}")
    st.subheader(f"Tổng: {money(total)}")
    if blocked:
        st.warning(blocked)
    people = st.number_input("Chia tiền nhóm (số người)", 1, 20, 1)
    if people > 1:
        st.info(f"Mỗi người khoảng {money(-(-total // people))}")
    if not st.session_state.user:
        return st.warning("Đăng nhập ở thanh bên để đặt hàng.")
    method = st.radio("Thanh toán", ["Chuyển khoản / VietQR", "Tiền mặt khi nhận (COD)" if delivery else "Trả tại quầy"])
    transfer = method.startswith("Chuyển")
    phone = st.text_input("Số điện thoại")
    address = st.text_input("Địa chỉ giao hàng" if delivery else "Số bàn hoặc giờ đến lấy")
    note = st.text_input("Ghi chú")
    bank = holder = account = ""
    if transfer:
        st.markdown("**Tài khoản của bạn** (dùng khi cần hoàn tiền)")
        bank = st.selectbox("Ngân hàng", bank_list(), index=None, placeholder="Chọn ngân hàng")
        holder = st.text_input("Tên chủ tài khoản").upper().strip()
        account = st.text_input("Số tài khoản").strip()
    if st.button("Đặt hàng", type="primary", disabled=bool(blocked)):
        if transfer and not all(OWNER.get(k) for k in ("bank", "display", "name", "acc")):
            st.error("Cửa hàng chưa cấu hình thông tin nhận chuyển khoản. Vui lòng chọn COD hoặc liên hệ cửa hàng.")
        elif not re.fullmatch(r"0\d{9}", phone) or not address.strip():
            st.error("Nhập số điện thoại 10 số và địa chỉ.")
        elif transfer and not (bank and holder and re.fullmatch(r"\d{6,19}", account)):
            st.error("Chọn ngân hàng, nhập tên và số tài khoản (6–19 chữ số).")
        elif shop.delivery_charge(subtotal, delivery, db.settings()) != (fee, None):
            st.error("Quy định của quán vừa thay đổi, vui lòng tải lại trang.")
        else:
            oid = db.add_order(username=st.session_state.user, total=total, method=method,
                               items=", ".join(f"{n} x{q}" for n, q in cart.items()),
                               phone=phone, address=address, note=note,
                               bank=bank, holder=holder, account=account)
            st.session_state.last = (oid, total, transfer)
            cart.clear()
            st.rerun()

def page_orders():
    st.header("Đơn của tôi")
    u = st.session_state.user
    if not u:
        return st.warning("Đăng nhập để xem đơn.")
    st.metric("Điểm thành viên", db.points(u))
    for o in db.orders(u):
        with st.expander(f"BV{o['id']} · {money(o['total'])} · {o['status']}"):
            st.write(o["items"])
            st.progress(0 if o["status"] == "Đã hủy" else (STATUS.index(o["status"]) + 1) / 4)
            st.write("Đã thanh toán ✅" if o["paid"] else "Chưa xác nhận thanh toán")
            if not o["paid"] and o["method"].startswith("Chuyển") and o["status"] != "Đã hủy":
                show_qr(o["id"], o["total"])
            if o["status"] == "Chờ xác nhận":
                sure = st.checkbox("Tôi muốn hủy đơn này", key=f"sure{o['id']}")
                if st.button("Hủy đơn", key=f"cancel{o['id']}", disabled=not sure):
                    if db.cancel_order(u, o["id"]):
                        st.rerun()
                    st.error("Quán đã nhận đơn nên không hủy được nữa.")

def reply(q):
    user = st.session_state.user
    return chatbot.reply(q, MENU, orders=db.orders(user) if user else None,
                         points=db.points(user) if user else 0,
                         phone=db.settings()["phone"] or db.secret("SHOP_PHONE"))

def page_chat():
    st.header("Trợ lý Bếp Việt")
    log = st.session_state.setdefault("chat", [("assistant", "Chào bạn, hôm nay muốn ăn gì?")])
    if q := st.chat_input("Ví dụ: đơn BV12 hoàn tiền thế nào?"):
        log += [("user", q), ("assistant", reply(q))]
    for role, text in log:
        st.chat_message(role).text(text)

def admin_settings(actor):
    with st.expander("Cài đặt quán"):
        now = db.settings()
        with st.form("settings_form", border=False):
            is_open = st.toggle("Quán đang mở cửa", now["is_open"])
            fee = st.number_input("Phí giao hàng (đ)", 0, 500000, now["delivery_fee"], 1000)
            minimum = st.number_input("Đơn giao tối thiểu (đ)", 0, 5000000, now["min_order_amount"], 5000)
            phone = st.text_input("Số điện thoại quán", now["phone"])
            if st.form_submit_button("Lưu cài đặt"):
                db.save_settings(actor, delivery_fee=fee, min_order_amount=minimum,
                                 is_open=is_open, phone=phone.strip())
                st.success("Đã lưu.")

def admin_menu_editor(actor):
    with st.expander("Quản lý thực đơn"):
        dishes = {d["name"]: d for d in db.admin_menu(actor)}
        choice = st.selectbox("Món", ["➕ Món mới", *dishes], key="dish_choice",
                              format_func=lambda n: n if n not in dishes or dishes[n]["available"] else f"{n} (đang ẩn)")
        new = choice not in dishes
        d = dishes.get(choice, {"category": None, "price": 30000, "kcal": 0,
                                "allergens": [], "image": "", "available": True})
        cats = db.categories()
        with st.form(f"dish_{choice}", border=False):
            name = st.text_input("Tên món") if new else choice
            category = st.selectbox("Loại", cats, index=cats.index(d["category"]) if d["category"] in cats else 0)
            price = st.number_input("Giá (đ)", 0, 10000000, d["price"], 1000)
            kcal = st.number_input("Calo (kcal)", 0, 5000, d["kcal"], 10)
            allergens = st.multiselect("Dị ứng", sorted({*shop.ALLERGENS, *d["allergens"]}), d["allergens"])
            image = st.text_input("Link ảnh (https://...)", d["image"]).strip()
            available = st.checkbox("Đang bán", d["available"])
            if st.form_submit_button("Lưu món", type="primary"):
                error = db.save_dish(actor, name=name, category=category, price=price, kcal=kcal,
                                     allergens=allergens, image=image, available=available, new=new)
                if error:
                    st.error(error)
                else:
                    st.toast(f"Đã lưu {name}")
                    st.rerun()

def page_admin():
    st.header("Quản trị")
    actor = st.session_state.user
    role = db.user_role(actor) if actor else "customer"
    if role not in {"admin", "staff"}:
        return st.error("Bạn không có quyền truy cập khu vực quản trị.")

    st.caption("Quyền hiện tại: " + ("Admin" if role == "admin" else "Nhân viên"))

    if role == "admin":
        with st.expander("Tạo tài khoản nhân viên", expanded=False):
            with st.form("create_staff_form", clear_on_submit=True):
                new_username = st.text_input("Tên đăng nhập nhân viên")
                new_password = st.text_input("Mật khẩu tạm thời", type="password")
                confirm_password = st.text_input("Nhập lại mật khẩu", type="password")
                submitted = st.form_submit_button("Tạo tài khoản Staff", type="primary")
            if submitted:
                if new_password != confirm_password:
                    st.error("Hai mật khẩu không khớp.")
                else:
                    error = db.create_staff(actor, new_username, new_password)
                    if error:
                        st.error(error)
                    else:
                        st.success("Đã tạo tài khoản Staff. Hãy gửi tên đăng nhập và mật khẩu tạm thời cho nhân viên qua kênh riêng.")
                        st.rerun()


        with st.expander("Quản lý tài khoản nhân viên", expanded=False):
            staff_accounts = db.staff_accounts(actor)
            if not staff_accounts:
                st.info("Chưa có tài khoản Staff.")
            else:
                staff_names = [item["username"] for item in staff_accounts]
                selected_staff = st.selectbox(
                    "Chọn nhân viên",
                    staff_names,
                    key="manage_staff_selected"
                )
                selected_info = next(
                    item for item in staff_accounts
                    if item["username"] == selected_staff
                )
                active = selected_info.get("is_active") is not False
                st.caption("Trạng thái: " + ("Đang hoạt động" if active else "Đã khóa"))
                if active:
                    if st.button("Khóa tài khoản nhân viên", key="disable_staff"):
                        db.set_staff_active(actor, selected_staff, False)
                        st.success("Đã khóa tài khoản nhân viên.")
                        st.rerun()
                else:
                    if st.button("Mở khóa tài khoản nhân viên", key="enable_staff"):
                        db.set_staff_active(actor, selected_staff, True)
                        st.success("Đã mở khóa tài khoản nhân viên.")
                        st.rerun()

                with st.form("reset_staff_password_form", clear_on_submit=True):
                    replacement_password = st.text_input(
                        "Mật khẩu mới (tối thiểu 8 ký tự)",
                        type="password"
                    )
                    replacement_confirm = st.text_input(
                        "Nhập lại mật khẩu mới",
                        type="password"
                    )
                    reset_submitted = st.form_submit_button(
                        "Đặt lại mật khẩu",
                        type="primary"
                    )
                if reset_submitted:
                    if replacement_password != replacement_confirm:
                        st.error("Hai mật khẩu không khớp.")
                    else:
                        try:
                            db.reset_staff_password(
                                actor, selected_staff, replacement_password
                            )
                            st.success("Đã đặt lại mật khẩu. Hãy gửi mật khẩu mới cho nhân viên qua kênh riêng.")
                        except ValueError as exc:
                            st.error(str(exc))

    if role == "admin":
        admin_settings(actor)
        admin_menu_editor(actor)

    rows = db.orders(actor=actor)
    if not rows:
        return st.info("Chưa có đơn.")
    df = pd.DataFrame(rows)
    if role == "admin":
        st.metric("Doanh thu đã thu", money(int(df.loc[(df.paid == 1) & (df.status != "Đã hủy"), "total"].sum())))
    # Staff không được xem doanh thu hoặc dữ liệu ngân hàng của khách hàng.
    hidden_columns = ["acc_enc", "points_awarded"]
    if role == "staff":
        hidden_columns += ["bank", "holder", "acc_last4"]
    st.dataframe(df.drop(columns=hidden_columns, errors="ignore"), hide_index=True)
    o = st.selectbox("Cập nhật đơn", rows, format_func=lambda r: f"BV{r['id']} · {r['status']}")
    status = st.selectbox("Trạng thái", STATUS, index=STATUS.index(o["status"]), key=f"s{o['id']}")
    if role == "admin":
        paid = st.checkbox("Đã nhận tiền", bool(o["paid"]), key=f"p{o['id']}")
    else:
        paid = bool(o["paid"])
        st.caption("Trạng thái thanh toán: " + ("Đã nhận tiền" if paid else "Chưa xác nhận"))
    if st.button("Lưu"):
        db.update_order(o["id"], status, paid, actor=actor)
        st.rerun()
    if role == "admin" and o["acc_enc"] and db.cipher() and st.checkbox("Xem số TK khách để hoàn tiền"):
        st.code(db.cipher().decrypt(o["acc_enc"]).decode())

st.set_page_config("Bếp Việt", "🍜", layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@800&family=Be+Vietnam+Pro:wght@400;600&display=swap');
html,body,p,button,input{font-family:'Be Vietnam Pro',sans-serif}
h1,h2,h3{font-family:'Bricolage Grotesque',sans-serif!important}
.hero{padding:56px 32px;border-radius:32px 32px 160px 32px;margin-bottom:20px;
 background:linear-gradient(90deg,#0f3d2ef2 35%,#0f3d2e55),url('https://images.unsplash.com/photo-1504674900247-0877df9cc836?w=1400&q=80') center/cover}
.hero h1{color:#ffc233;font-size:clamp(2.4rem,6vw,5rem);line-height:1.1}
.hero p{color:#fff;font-size:1.2rem}
[data-testid="stImage"] img{border-radius:80px 80px 12px 12px}
[data-testid="stSidebar"]{background:#0f3d2e}
[data-testid="stSidebar"] :is(h2,p,label){color:#f4fbf1}
[data-testid="stSidebar"] input{color:#14281f}
.brand{padding:18px;border-radius:20px 20px 60px 20px;background:#ffc233;margin-bottom:12px}
[data-testid="stSidebar"] .brand :is(b,p){color:#0f3d2e;margin:0}
.brand b{font:800 2rem 'Bricolage Grotesque',sans-serif}
[data-testid="stSidebar"] button{border-radius:999px;border:1px solid #ffffff33;background:transparent;justify-content:flex-start;padding-left:18px}
[data-testid="stSidebar"] button:hover{background:#ffffff1f;border-color:#ffc233}
[data-testid="stSidebar"] button[kind="primary"]{background:#e4432d;border-color:#e4432d}
[data-testid="stSidebar"] [data-testid="stTextInput"] button{border:0;padding:0 8px}
[data-testid="stSidebar"] [data-testid="stTextInput"] button *{color:#14281f}
</style>""", unsafe_allow_html=True)
db.init()
# Lay thuc don tu Supabase
MENU = db.menu()
st.session_state.setdefault("cart", {})
for _name in [n for n in st.session_state.cart if n not in MENU]:
    del st.session_state.cart[_name]
    st.toast(f"{_name} đã ngừng bán nên được bỏ khỏi giỏ")
st.session_state.setdefault("user", None)
st.session_state.setdefault("role", "customer")

PAGES = {"Thực đơn": (page_menu, "restaurant_menu"), "Giỏ hàng": (page_cart, "shopping_bag"),
         "Đơn của tôi": (page_orders, "receipt_long"), "Chatbot": (page_chat, "forum"),
         "Quản trị": (page_admin, "lock")}
st.session_state.setdefault("page", "Thực đơn")

def go(name):
    st.session_state.page = name

def auth_form(key, label, action):
    with st.form(key, border=False):
        u = st.text_input("Tên đăng nhập", key=key + "u").strip()
        p = st.text_input("Mật khẩu", type="password", key=key + "p")
        if st.form_submit_button(label, use_container_width=True):
            err = action(u, p)
            if err:
                st.error(err)
            else:
                st.session_state.user = u
                st.session_state.role = db.user_role(u)
                st.rerun()

def social_providers():
    """Only providers that are fully configured in secrets get a button."""
    auth = db.secret("auth") or {}
    if not (auth.get("redirect_uri") and auth.get("cookie_secret")):
        return []
    keys = ("client_id", "client_secret", "server_metadata_url")
    return [(name, label) for name, label in (("google", "Google"), ("auth0", "Facebook"))
            if all((auth.get(name) or {}).get(k) for k in keys)]

providers = social_providers()
social_error = None
if providers and not st.session_state.user and st.user.get("is_logged_in"):
    name, social_error = db.social_login(
        st.user.get("iss"), st.user.get("sub"), st.user.get("email") or st.user.get("name"))
    if name:
        st.session_state.user = name
        st.session_state.role = db.user_role(name)

with st.sidebar:
    st.markdown("<div class='brand'><b>Bếp Việt 🍜</b><p>Nóng hổi, giao tận tay</p></div>",
                unsafe_allow_html=True)
    count = sum(st.session_state.cart.values())
    for name, (_, icon) in PAGES.items():
        if name == "Quản trị" and st.session_state.role not in {"admin", "staff"}:
            continue
        label = f"{name} ({count})" if name == "Giỏ hàng" and count else name
        st.button(label, key="nav" + name, icon=f":material/{icon}:", on_click=go, args=(name,),
                  type="primary" if st.session_state.page == name else "secondary",
                  use_container_width=True)
    st.divider()
    if st.session_state.user:
        st.markdown(f"**Xin chào, {st.session_state.user.split('~')[0]}** 👋")
        if st.button("Đăng xuất", icon=":material/logout:", use_container_width=True):
            st.session_state.clear()
            if providers and st.user.get("is_logged_in"):
                st.logout()
            st.rerun()
    else:
        t1, t2 = st.tabs(["Đăng nhập", "Đăng ký"])
        with t1:
            auth_form("in", "Đăng nhập", db.login)
        with t2:
            auth_form("up", "Tạo tài khoản", db.register)
        if social_error:
            st.error(social_error)
            st.button("Thoát tài khoản này", on_click=st.logout)
        else:
            for provider, label in providers:
                st.button(f"Đăng nhập bằng {label}", key=f"oauth_{provider}",
                          on_click=st.login, args=(provider,), use_container_width=True)
PAGES[st.session_state.page][0]()
