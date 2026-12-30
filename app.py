import random, re
from urllib.parse import quote
import pandas as pd
import streamlit as st
import ai
import chatbot
import db
import shop
import stats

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
STATUS = ["Chờ xác nhận", "Đang chuẩn bị", "Đang giao", "Hoàn thành", "Đã hủy"]
money = lambda x: f"{x:,}đ".replace(",", ".")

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
    with col.container(border=True, key=f"dish_{key}_{name}"):
        if img:
            st.image(img, use_container_width=True)
        else:
            st.markdown("<div class='dish-placeholder'>🍜<span>Đang chuẩn bị món ngon</span></div>", unsafe_allow_html=True)
        st.caption(f"{cat} · {kcal} kcal")
        st.markdown(f"### {name}")
        st.markdown(f"<div class='dish-price'>{money(price)}</div>", unsafe_allow_html=True)
        st.caption(f"Thông tin dị ứng: {allergy}" if allergy else "Không có dị ứng phổ biến được khai báo")
        st.button("＋ Thêm vào giỏ", key=key + name, on_click=add, args=(name,),
                  type="primary", use_container_width=True)


def grid(names, key):
    if not names:
        st.info("Chưa tìm thấy món phù hợp. Bạn thử đổi từ khóa hoặc bộ lọc nhé.")
        return
    for i in range(0, len(names), 3):
        for n, col in zip(names[i:i + 3], st.columns(3)):
            card(n, col, key)


def page_menu():
    st.markdown(
        "<section class='hero'>"
        "<div class='hero-food' aria-hidden='true'><i>🍜</i><i>🥗</i><i>🧋</i><i>🍚</i></div>"
        "<div class='hero-copy'>"
        "<span class='hero-kicker'>BẾP VIỆT · MÓN NGON MỖI NGÀY</span>"
        "<h1>Đói bụng rồi?<br><em>Để Bếp Việt lo.</em></h1>"
        "<p>Món ngon nóng hổi, chọn món yêu thích và đặt hàng chỉ trong vài bước.</p>"
        "<div class='hero-note'>✦ Nguyên liệu chọn lọc &nbsp; · &nbsp; Phục vụ tận tâm</div>"
        "</div></section>",
        unsafe_allow_html=True
    )
    ticker = "".join(f"<span>{t}</span>" for t in (
        "🥬 Tươi ngon mỗi ngày", "🍲 Đặt món thật dễ dàng", "💚 Bếp Việt phục vụ bạn",
        "🛵 Giao tận tay", "📱 Thanh toán VietQR", "🎁 Tích điểm thưởng"))
    st.markdown(f"<div class='ticker'><div>{ticker}</div><div aria-hidden='true'>{ticker}</div></div>",
                unsafe_allow_html=True)

    with st.expander("🎲 Chưa biết ăn gì? Để Bếp Việt chọn giúp", expanded=False):
        budget = st.slider("Ngân sách của bạn", 60000, 300000, 100000, 10000, format="%dđ")
        if st.button("✨ Gợi ý combo cho tôi", type="primary"):
            avoid_for_combo = set(st.session_state.get("avoid", []))
            available = [n for n, v in MENU.items()
                         if not avoid_for_combo & set(v[3].split(","))]
            combos = [(main, drink) for main in available for drink in available
                      if MENU[main][0] in ("Món chính", "Healthy")
                      and MENU[drink][0] == "Đồ uống"
                      and MENU[main][1] + MENU[drink][1] <= budget]
            st.session_state.combo = random.choice(combos) if combos else ()
        combo = st.session_state.get("combo")
        if combo:
            st.success("Combo gợi ý dành cho bạn")
            grid([n for n in combo if n in MENU], "spin")
        elif combo == ():
            st.info("Chưa có combo phù hợp. Hãy tăng ngân sách hoặc điều chỉnh bộ lọc dị ứng.")

    st.markdown(
        "<div class='section-heading'><span>THỰC ĐƠN</span>"
        "<h2>Chọn món bạn yêu thích</h2>"
        "<p>Khám phá những món ngon đang có tại Bếp Việt.</p></div>",
        unsafe_allow_html=True
    )
    with st.container(border=True):
        a, b, c, d = st.columns([1.35, 1, 1.15, 1])
        q = a.text_input("🔎 Tìm món", placeholder="Nhập tên món...")
        categories = ["Tất cả"] + sorted({v[0] for v in MENU.values()})
        cat = b.selectbox("Danh mục", categories)
        avoid = set(c.multiselect("Loại trừ dị ứng",
                                  ["gluten", "sữa", "hải sản", "trứng"], key="avoid"))
        sort_by = d.selectbox("Sắp xếp",
                              ["Gợi ý", "Giá thấp đến cao", "Giá cao đến thấp", "Tên A–Z"])

    names = [n for n, v in MENU.items()
             if q.strip().casefold() in n.casefold()
             and cat in ("Tất cả", v[0])
             and not avoid & set(v[3].split(","))]
    if sort_by == "Giá thấp đến cao":
        names.sort(key=lambda n: MENU[n][1])
    elif sort_by == "Giá cao đến thấp":
        names.sort(key=lambda n: MENU[n][1], reverse=True)
    elif sort_by == "Tên A–Z":
        names.sort(key=str.casefold)
    st.caption(f"Đang hiển thị **{len(names)}** món phù hợp")
    grid(names, "menu")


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
    if st.button("Đặt hàng", type="primary", disabled=bool(blocked)):
        if transfer and not all(OWNER.get(k) for k in ("bank", "display", "name", "acc")):
            st.error("Cửa hàng chưa cấu hình thông tin nhận chuyển khoản. Vui lòng chọn COD hoặc liên hệ cửa hàng.")
        elif not re.fullmatch(r"0\d{9}", phone) or not address.strip():
            st.error("Nhập số điện thoại 10 số và địa chỉ.")
        elif shop.delivery_charge(subtotal, delivery, db.settings()) != (fee, None):
            st.error("Quy định của quán vừa thay đổi, vui lòng tải lại trang.")
        else:
            oid = db.add_order(username=st.session_state.user, total=total, method=method,
                               items=", ".join(f"{n} x{q}" for n, q in cart.items()),
                               phone=phone, address=address, note=note)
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

QUICK = ["Đơn của tôi", "Hoàn tiền", "Món dưới 50k", "Gợi ý món cho bữa trưa"]
AI_LIMIT = 20  # per session, to protect the free quota

def reply(q, history=()):
    user = st.session_state.user
    store = db.settings()
    key = db.secret("GEMINI_API_KEY")
    used = st.session_state.get("ai_used", 0)
    if key and used < AI_LIMIT and not chatbot.is_order_question(q):
        st.session_state.ai_used = used + 1
        # only earlier menu questions and their answers are sent as context
        answer, st.session_state.ai_error = ai.ask([*history, ("user", q)], MENU, store, key,
                        db.secret("GEMINI_MODEL") or "gemini-3.5-flash-lite")
        if answer:
            st.session_state.setdefault("ai_turns", []).extend([("user", q), ("assistant", answer)])
            return answer
    return chatbot.reply(q, MENU, orders=db.orders(user) if user else None,
                         points=db.points(user) if user else 0,
                         phone=store["phone"] or db.secret("SHOP_PHONE"))

def page_chat():
    st.header("Trợ lý Bếp Việt")
    greeting = [("assistant", "Chào bạn, hôm nay muốn ăn gì?")]
    log = st.session_state.setdefault("chat", list(greeting))
    if db.secret("GEMINI_API_KEY"):
        st.caption("Câu hỏi về món được gửi tới Google Gemini. Đừng nhập thông tin cá nhân.")
    picked = None
    for col, text in zip(st.columns(len(QUICK)), QUICK):
        if col.button(text, key=f"quick_{text}", use_container_width=True):
            picked = text
    typed = st.chat_input("Hỏi về món, đơn hàng, hoàn tiền...")
    if q := typed or picked:
        with st.spinner("Đang trả lời..."):
            answer = reply(q, st.session_state.get("ai_turns", [])[-6:])
        log += [("user", q), ("assistant", answer)]
    for role, text in log:
        st.chat_message(role, avatar="🍜" if role == "assistant" else "🙂").text(text)
    if st.session_state.get("role") == "admin":  # diagnostics are for the owner only
        if not db.secret("GEMINI_API_KEY"):
            st.caption("AI chưa bật: app không đọc được GEMINI_API_KEY.")
        elif st.session_state.get("ai_error"):
            st.caption(f"AI đang lỗi: {st.session_state.ai_error}")
    if len(log) > 1 and st.button("Xóa hội thoại"):
        st.session_state.chat = list(greeting)
        st.session_state.ai_turns = []
        st.rerun()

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

def admin_dashboard(rows):
    data = stats.summarize(rows)
    st.subheader("Dashboard")
    a, b, c, d = st.columns(4)
    a.metric("Doanh thu đã thu", money(data["revenue"]))
    b.metric("Số đơn", data["orders"])
    c.metric("Trung bình / đơn đã thu", money(data["average"]))
    d.metric("Tỷ lệ hủy", f"{data['cancel_rate']:.0%}")
    left, right = st.columns(2)
    left.caption("Doanh thu đã thu theo ngày đặt (đ)")
    if len(data["daily"]):
        left.bar_chart(data["daily"])
    else:
        left.info("Chưa có đơn đã thanh toán.")
    right.caption("Top 5 món bán chạy (số phần, không tính đơn hủy)")
    if len(data["top"]):
        right.bar_chart(data["top"], horizontal=True)
    else:
        right.info("Chưa có dữ liệu.")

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
        st.info("Chưa có đơn hàng.")
        return

    df = pd.DataFrame(rows)
    active_orders = df[df["status"] != "Đã hủy"] if "status" in df else df
    pending_count = int((df["status"] == "Chờ xác nhận").sum())
    preparing_count = int((df["status"] == "Đang chuẩn bị").sum())
    delivery_count = int((df["status"] == "Đang giao").sum())
    completed_count = int((df["status"] == "Hoàn thành").sum())

    st.markdown(
        "<div class='admin-orders-heading'><span>TRUNG TÂM VẬN HÀNH</span>"
        "<h2>Quản lý đơn hàng</h2><p>Theo dõi và xử lý đơn hàng tại Bếp Việt.</p></div>",
        unsafe_allow_html=True
    )
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Tổng đơn", len(df))
    k2.metric("Chờ xác nhận", pending_count)
    k3.metric("Đang xử lý", preparing_count + delivery_count)
    k4.metric("Hoàn thành", completed_count)
    if role == "admin":
        admin_dashboard(rows)

    st.markdown("#### Danh sách đơn hàng")
    with st.container(border=True):
        f1, f2 = st.columns([1.7, 1])
        search_order = f1.text_input(
            "Tìm đơn hàng",
            placeholder="Mã đơn, khách hàng, món ăn...",
            key="admin_order_search"
        ).strip().casefold()
        status_filter = f2.selectbox(
            "Lọc trạng thái",
            ["Tất cả trạng thái", *STATUS],
            key="admin_order_status_filter"
        )

    visible = list(rows)
    if status_filter != "Tất cả trạng thái":
        visible = [r for r in visible if r.get("status") == status_filter]
    if search_order:
        visible = [
            r for r in visible
            if search_order in str(r.get("id", "")).casefold()
            or search_order in str(r.get("username", "")).casefold()
            or search_order in str(r.get("items", "")).casefold()
            or search_order in str(r.get("phone", "")).casefold()
        ]

    st.caption(f"Đang hiển thị {len(visible)} / {len(rows)} đơn hàng")
    hidden_columns = ["acc_enc", "points_awarded"]
    if role == "staff":
        hidden_columns += ["bank", "holder", "acc_last4"]
    if visible:
        view_df = pd.DataFrame(visible).drop(columns=hidden_columns, errors="ignore")
        st.dataframe(view_df, hide_index=True, use_container_width=True)
    else:
        st.info("Không tìm thấy đơn hàng phù hợp với bộ lọc.")

    st.markdown("#### Cập nhật đơn hàng")
    if not visible:
        st.caption("Hãy điều chỉnh bộ lọc để chọn đơn cần cập nhật.")
        return
    order_labels = {
        f"BV{r['id']} · {r['status']} · {r.get('username', 'Khách hàng')}": r
        for r in visible
    }
    selected_label = st.selectbox("Chọn đơn cần xử lý", list(order_labels), key="admin_order_selected")
    o = order_labels[selected_label]
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.markdown(f"**Mã đơn**\n\nBV{o['id']}")
        c2.markdown(f"**Khách hàng**\n\n{o.get('username', '—')}")
        c3.markdown(f"**Giá trị đơn**\n\n{money(o['total'])}")
        st.markdown(f"**Món đã đặt:** {o.get('items', '—')}")
        st.markdown(f"**Thanh toán:** {'Đã nhận tiền' if o['paid'] else 'Chưa xác nhận'}")
        if role == "staff":
            st.caption("Nhân viên chỉ cập nhật trạng thái đơn; xác nhận thanh toán thuộc quyền Admin.")
        u1, u2 = st.columns([1.4, 1])
        status = u1.selectbox(
            "Trạng thái đơn hàng",
            STATUS,
            index=STATUS.index(o["status"]),
            key=f"admin_status_{o['id']}"
        )
        if role == "admin":
            paid = u2.checkbox("Đã nhận tiền", bool(o["paid"]), key=f"admin_paid_{o['id']}")
        else:
            paid = bool(o["paid"])
            u2.text_input(
                "Trạng thái thanh toán",
                value="Đã nhận tiền" if paid else "Chưa xác nhận",
                disabled=True,
                key=f"admin_paid_readonly_{o['id']}"
            )
        if st.button("Lưu thay đổi", type="primary", key=f"save_order_{o['id']}"):
            db.update_order(o["id"], status, paid, actor=actor)
            st.success(f"Đã cập nhật đơn BV{o['id']}.")
            st.rerun()

        if role == "admin" and o.get("acc_enc") and db.cipher():
            with st.expander("Thông tin tài khoản hoàn tiền (Admin)"):
                if st.checkbox("Xác nhận xem số tài khoản khách hàng", key=f"reveal_account_{o['id']}"):
                    st.code(db.cipher().decrypt(o["acc_enc"]).decode())

st.set_page_config("Bếp Việt", "🍜", layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@800&family=Be+Vietnam+Pro:wght@400;600&display=swap');
html,body,p,button,input{font-family:'Be Vietnam Pro',sans-serif}
h1,h2,h3{font-family:'Bricolage Grotesque',sans-serif!important}
.hero{position:relative;overflow:hidden;min-height:340px;display:flex;align-items:center;
 padding:clamp(28px,5vw,64px);border-radius:28px 28px 100px 28px;margin:8px 0 22px;
 background:linear-gradient(90deg,rgba(10,48,35,.97) 0%,rgba(10,48,35,.88) 48%,rgba(10,48,35,.22) 100%),
 url('https://images.unsplash.com/photo-1504674900247-0877df9cc836?w=1500&q=85') center/cover;
 box-shadow:0 18px 48px rgba(15,61,46,.13)}
.hero-copy{max-width:690px}
.hero-kicker{display:inline-block;color:#ffc233;font-size:.76rem;font-weight:700;letter-spacing:.16em;margin-bottom:14px}
.hero h1{color:#fff;font-size:clamp(2.5rem,5.5vw,4.7rem);line-height:1.08;margin:0 0 16px}
.hero h1 em{font-style:normal;color:#ffc233}
.hero p{color:#f5f8f4;font-size:1.08rem;line-height:1.7;max-width:560px}
.hero-note{color:#f8d36e;font-size:.88rem;font-weight:600;margin-top:24px}
.section-heading{margin:30px 0 16px}
.section-heading>span{font-size:.72rem;font-weight:700;letter-spacing:.18em;color:#d84b32}
.section-heading h2{font-size:2rem;margin:.25rem 0;color:#153d2f}
.section-heading p{color:#65756d;margin:0}
.dish-price{font-size:1.25rem;font-weight:800;color:#d94a32;margin:.2rem 0 .6rem}
.dish-placeholder{height:190px;border-radius:18px;background:linear-gradient(135deg,#f5ead1,#e5efdf);
 display:flex;align-items:center;justify-content:center;flex-direction:column;font-size:2.4rem;color:#315b43}
.dish-placeholder span{font-size:.8rem;font-weight:600;margin-top:8px}
[data-testid="stImage"] img{border-radius:18px;transition:transform .25s ease,filter .25s ease}
[data-testid="stImage"] img:hover{transform:scale(1.015);filter:saturate(1.06)}
div[data-testid="stVerticalBlockBorderWrapper"]{border-radius:22px;transition:box-shadow .2s ease}
div[data-testid="stVerticalBlockBorderWrapper"]:hover{box-shadow:0 12px 28px rgba(15,61,46,.09)}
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

/* Sidebar premium motion refresh */
[data-testid="stSidebar"]{
  background:
    radial-gradient(circle at 12% 5%, rgba(255,194,51,.13), transparent 27%),
    radial-gradient(circle at 100% 72%, rgba(228,67,45,.12), transparent 25%),
    linear-gradient(160deg,#0b3025 0%,#104633 55%,#0b3025 100%);
  border-right:1px solid rgba(255,255,255,.08);
}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{padding:1.15rem .9rem 1.5rem}
.brand{
  position:relative;overflow:hidden;
  padding:24px 20px 22px;border-radius:24px 24px 66px 24px;
  background:linear-gradient(135deg,#ffd45b 0%,#ffc233 58%,#f4a928 100%);
  margin:4px 0 22px;
  box-shadow:0 14px 30px rgba(0,0,0,.18),inset 0 1px 0 rgba(255,255,255,.45);
  animation:brandEnter .75s cubic-bezier(.2,.8,.2,1) both;
}
.brand:before{
  content:"";position:absolute;width:145px;height:145px;right:-48px;top:-72px;
  border:1px solid rgba(15,61,46,.13);border-radius:50%;
  box-shadow:0 0 0 14px rgba(15,61,46,.045),0 0 0 29px rgba(15,61,46,.035);
}
.brand:after{
  content:"";position:absolute;top:-60%;left:-35%;width:25%;height:220%;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.35),transparent);
  transform:rotate(24deg);animation:brandShine 6s ease-in-out infinite;
}
[data-testid="stSidebar"] .brand b{
  display:block;position:relative;z-index:1;
  font:800 clamp(2rem,4vw,2.45rem) 'Bricolage Grotesque',sans-serif;
  letter-spacing:-.045em;color:#103b2d;margin:0 0 3px;
}
[data-testid="stSidebar"] .brand p{
  position:relative;z-index:1;color:#174735;margin:0;
  font-size:1.02rem;font-weight:600;letter-spacing:-.02em;
}
[data-testid="stSidebar"] button{
  min-height:54px;border-radius:17px;border:1px solid rgba(255,255,255,.16);
  background:rgba(255,255,255,.045);justify-content:flex-start;
  padding:0 18px;margin:7px 0;
  box-shadow:0 4px 12px rgba(0,0,0,.06);
  transition:transform .22s ease,background .22s ease,border-color .22s ease,box-shadow .22s ease;
}
[data-testid="stSidebar"] button:hover{
  transform:translateX(5px);background:rgba(255,255,255,.12);
  border-color:#ffc233;box-shadow:0 8px 20px rgba(0,0,0,.14);
}
[data-testid="stSidebar"] button[kind="primary"]{
  color:#fff;background:linear-gradient(110deg,#e4432d,#f05a3d);
  border-color:transparent;box-shadow:0 8px 20px rgba(228,67,45,.25);
}
[data-testid="stSidebar"] button[kind="primary"]:hover{
  background:linear-gradient(110deg,#f05237,#e4432d);
  box-shadow:0 11px 24px rgba(228,67,45,.32);
}
[data-testid="stSidebar"] [data-testid="stTabs"]{
  margin-top:22px;padding:13px 13px 8px;border-radius:22px;
  background:rgba(255,255,255,.065);border:1px solid rgba(255,255,255,.1);
  box-shadow:0 12px 28px rgba(0,0,0,.1);
  animation:authEnter .7s .18s ease both;
}
[data-testid="stSidebar"] [data-testid="stTabs"] button{
  min-height:42px;margin:0 4px;border:0;border-radius:12px;
  background:transparent;box-shadow:none;justify-content:center;padding:0 8px;
}
[data-testid="stSidebar"] [data-testid="stTabs"] button:hover{transform:translateY(-2px)}
[data-testid="stSidebar"] [data-testid="stTextInput"] input{
  min-height:44px;border-radius:12px;border:1px solid rgba(255,255,255,.22);
  background:#fff;color:#173b2e;transition:border-color .2s,box-shadow .2s;
}
[data-testid="stSidebar"] [data-testid="stTextInput"] input:focus{
  border-color:#ffc233;box-shadow:0 0 0 3px rgba(255,194,51,.18);
}
[data-testid="stSidebar"] [data-testid="stTextInput"] label{
  font-weight:600;color:#f4fbf1;
}
[data-testid="stSidebar"] [data-testid="stTabs"] [data-testid="stFormSubmitButton"] button{
  justify-content:center;min-height:46px;margin-top:10px;
  background:linear-gradient(110deg,#ffc233,#f5aa24);color:#123b2d;
  border:0;font-weight:800;box-shadow:0 7px 18px rgba(255,194,51,.18);
}
[data-testid="stSidebar"] [data-testid="stTabs"] [data-testid="stFormSubmitButton"] button:hover{
  background:linear-gradient(110deg,#ffda70,#ffc233);transform:translateY(-2px);
}
[data-testid="stSidebar"] hr{border-color:rgba(255,255,255,.13);margin:22px 0}
@keyframes brandEnter{from{opacity:0;transform:translateY(12px) scale(.98)}to{opacity:1;transform:translateY(0) scale(1)}}
@keyframes authEnter{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
@keyframes brandShine{0%,68%,100%{left:-35%}82%{left:125%}}
@media(prefers-reduced-motion:reduce){
  .brand,[data-testid="stSidebar"] [data-testid="stTabs"]{animation:none}
  [data-testid="stSidebar"] button,[data-testid="stImage"] img{transition:none}
}


/* More visible but gentle motion for the navigation panel */
[data-testid="stSidebar"]{
  background-size:180% 180%;
  animation:sidebarGlow 14s ease-in-out infinite alternate;
}
[data-testid="stSidebar"] .brand{
  animation:brandFloat 5s ease-in-out infinite,brandEnter .75s cubic-bezier(.2,.8,.2,1) both;
}
[data-testid="stSidebar"] button[kind="primary"]{
  position:relative;overflow:hidden;
}
[data-testid="stSidebar"] button[kind="primary"]:after{
  content:"";position:absolute;top:-80%;left:-55%;width:34%;height:260%;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.23),transparent);
  transform:rotate(22deg);animation:navShine 5s ease-in-out infinite;
  pointer-events:none;
}
[data-testid="stSidebar"] button:not([kind="primary"]):hover{
  transform:translateX(7px) scale(1.015);
}
[data-testid="stSidebar"] [data-testid="stTabs"]{
  box-shadow:0 12px 28px rgba(0,0,0,.1),0 0 0 1px rgba(255,194,51,.04);
}
@keyframes sidebarGlow{
  0%{background-position:0% 0%}
  100%{background-position:100% 100%}
}
@keyframes brandFloat{
  0%,100%{translate:0 0}
  50%{translate:0 -3px}
}
@keyframes navShine{
  0%,65%,100%{left:-55%}
  82%{left:130%}
}


/* Dish cards */
[class*="st-key-dish_"]{
  border:1px solid rgba(21,61,47,.10)!important;border-radius:24px!important;
  background:linear-gradient(155deg,#fff 0%,#fbfcf8 70%,#f3f8ec 100%);
  box-shadow:0 8px 24px rgba(20,54,40,.07);
  animation:riseIn .65s cubic-bezier(.2,.8,.2,1) backwards;
  transition:translate .3s cubic-bezier(.2,.8,.2,1),box-shadow .3s,border-color .3s;
}
[data-testid="stColumn"]:nth-child(2) [class*="st-key-dish_"]{animation-delay:.12s}
[data-testid="stColumn"]:nth-child(3) [class*="st-key-dish_"]{animation-delay:.24s}
[class*="st-key-dish_"]:hover{
  translate:0 -8px;border-color:rgba(228,67,45,.4)!important;
  box-shadow:0 22px 42px rgba(20,54,40,.16);
}
[class*="st-key-dish_"] [data-testid="stImage"],
[class*="st-key-dish_"] [data-testid="stImageContainer"]{overflow:hidden;border-radius:18px}
[class*="st-key-dish_"] img{
  width:100%;height:215px;object-fit:cover;border-radius:18px;
  transition:transform .6s cubic-bezier(.2,.8,.2,1),filter .35s;
}
[class*="st-key-dish_"]:hover img{transform:scale(1.09) rotate(1deg);filter:saturate(1.18)}
[class*="st-key-dish_"] .dish-placeholder{height:215px}
[class*="st-key-dish_"] h3{color:#153d2f;line-height:1.25}
.dish-price{
  display:inline-block;padding:5px 14px;border-radius:999px;background:#fdebe6;color:#c83f2b;
}
[class*="st-key-dish_"]:hover .dish-price{animation:pop .5s ease}
[data-testid="stMain"] button[kind="primary"]{
  position:relative;overflow:hidden;border:0;border-radius:14px;min-height:44px;font-weight:700;
  background:linear-gradient(110deg,#e4432d,#ff7a3d,#e4432d);background-size:200% 100%;
  box-shadow:0 7px 16px rgba(228,67,45,.2);
  transition:background-position .45s,translate .2s,box-shadow .2s;
}
[data-testid="stMain"] button[kind="primary"]:hover{
  background-position:100% 0;translate:0 -2px;box-shadow:0 12px 24px rgba(228,67,45,.32);
}
[data-testid="stMain"] button[kind="primary"]:active{scale:.96}


/* Hero banner: gentle animated depth and food-inspired accents */
.hero{
  isolation:isolate;
  background-size:cover,112% auto;
  animation:heroBackdrop 22s ease-in-out infinite alternate;
}
.hero:before{
  content:"";position:absolute;z-index:-1;right:7%;top:12%;
  width:clamp(110px,15vw,190px);aspect-ratio:1;border-radius:50%;
  border:1px solid rgba(255,194,51,.28);
  box-shadow:0 0 0 14px rgba(255,194,51,.045),0 0 0 30px rgba(255,194,51,.035);
  animation:heroOrbit 13s ease-in-out infinite;
  pointer-events:none;
}
.hero:after{
  content:"✦";position:absolute;right:13%;bottom:17%;
  color:rgba(255,194,51,.7);font-size:clamp(2rem,4vw,3.5rem);
  text-shadow:0 0 22px rgba(255,194,51,.3);
  animation:heroSparkle 4s ease-in-out infinite;
  pointer-events:none;
}
.hero-copy{animation:heroCopyEnter .85s cubic-bezier(.2,.8,.2,1) both}
.hero-kicker{
  padding:8px 13px;border:1px solid rgba(255,194,51,.28);
  border-radius:999px;background:rgba(8,42,30,.28);
}
.hero h1 em{text-shadow:0 5px 25px rgba(255,194,51,.13)}
.hero-note{
  display:inline-flex;padding:10px 15px;border-radius:999px;
  background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.14);
  backdrop-filter:blur(6px);
}
@keyframes heroBackdrop{
  0%{background-position:center,48% center}
  100%{background-position:center,58% center}
}
@keyframes heroOrbit{
  0%,100%{transform:translate3d(0,0,0) rotate(0deg);opacity:.65}
  50%{transform:translate3d(-12px,10px,0) rotate(18deg);opacity:1}
}
@keyframes heroSparkle{
  0%,100%{transform:translateY(0) scale(.85);opacity:.45}
  50%{transform:translateY(-10px) scale(1.12);opacity:1}
}
@keyframes heroCopyEnter{
  from{opacity:0;transform:translateY(18px)}
  to{opacity:1;transform:translateY(0)}
}
@media(max-width:768px){
  .hero{min-height:300px;background-size:cover,auto 120%}
  .hero:before{right:5%;top:7%;width:95px}
  .hero:after{right:8%;bottom:10%}
}
@media(prefers-reduced-motion:reduce){
  .hero,.hero:before,.hero:after,.hero-copy{animation:none}
}


/* Admin order management */
.admin-orders-heading{margin:10px 0 18px}
.admin-orders-heading>span{font-size:.72rem;font-weight:800;letter-spacing:.16em;color:#d84b32}
.admin-orders-heading h2{font-size:2rem;color:#153d2f;margin:.2rem 0}
.admin-orders-heading p{color:#65756d;margin:0}
[data-testid="stMain"] [data-testid="stMetric"]{padding:16px 18px;border:1px solid rgba(21,61,47,.10);border-radius:18px;background:linear-gradient(145deg,#fff,#f7faf4);box-shadow:0 7px 20px rgba(20,54,40,.045)}
[data-testid="stMain"] [data-testid="stMetricLabel"]{color:#587064;font-weight:600}
[data-testid="stMain"] [data-testid="stMetricValue"]{color:#153d2f;font-weight:800}


/* Page motion */
[class*="st-key-nav"] [data-testid="stIconMaterial"]{color:#ffc233}
[data-testid="stSidebar"] button[kind="primary"] [data-testid="stIconMaterial"]{color:#fff}
[data-testid="stApp"]{
  background:
    radial-gradient(circle at 85% 8%,rgba(255,194,51,.14),transparent 30%),
    radial-gradient(circle at 30% 95%,rgba(228,67,45,.08),transparent 32%),
    #fffdf8;
}
[data-testid="stHeader"]{background:transparent}
.hero h1 em{
  background:linear-gradient(100deg,#ffc233 20%,#fff1b8 40%,#ff8a3d 60%,#ffc233 80%);
  background-size:220% auto;-webkit-background-clip:text;background-clip:text;
  -webkit-text-fill-color:transparent;text-shadow:none;animation:shimmer 5s linear infinite;
}
.hero-food i{
  position:absolute;font-style:normal;font-size:clamp(2rem,4vw,3.4rem);pointer-events:none;
  filter:drop-shadow(0 10px 14px rgba(0,0,0,.35));animation:float 5s ease-in-out infinite;
}
.hero-food i:nth-child(1){right:21%;top:14%}
.hero-food i:nth-child(2){right:6%;top:38%;animation-delay:-1.2s}
.hero-food i:nth-child(3){right:27%;bottom:12%;animation-delay:-2.4s}
.hero-food i:nth-child(4){right:9%;bottom:9%;animation-delay:-3.6s}
.ticker{
  display:flex;overflow:hidden;padding:12px 0;margin-bottom:12px;border-radius:999px;white-space:nowrap;
  background:linear-gradient(100deg,#0f3d2e,#17573f,#0f3d2e);color:#fff;font-weight:600;
}
.ticker div{display:flex;flex-shrink:0;animation:marquee 24s linear infinite}
.ticker span{padding:0 28px}
.ticker:hover div{animation-play-state:paused}
.section-heading h2:after{
  content:"";display:block;height:5px;width:90px;margin-top:6px;border-radius:9px;
  background:linear-gradient(90deg,#e4432d,#ffc233,#e4432d);background-size:200% auto;
  animation:shimmer 3s linear infinite;
}
@keyframes riseIn{from{opacity:0;transform:translateY(34px) scale(.96)}to{opacity:1;transform:none}}
@keyframes shimmer{to{background-position:-220% center}}
@keyframes float{0%,100%{transform:translateY(0) rotate(-6deg)}50%{transform:translateY(-16px) rotate(8deg)}}
@keyframes marquee{to{transform:translateX(-100%)}}
@keyframes pop{50%{scale:1.14}}
@media(max-width:768px){
  .hero-food i:nth-child(1),.hero-food i:nth-child(3){display:none}
  .hero-food i:nth-child(2){top:6%}
  [class*="st-key-dish_"] img,[class*="st-key-dish_"] .dish-placeholder{height:185px}
}
@media(prefers-reduced-motion:reduce){
  *,*:before,*:after{animation:none!important;transition:none!important}
}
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
