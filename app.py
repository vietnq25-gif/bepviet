import hmac, random, re
from urllib.parse import quote
import pandas as pd
import requests
import streamlit as st
import db

OWNER = {"bank": "VCB", "name": "NGUYEN QUOC VIET", "acc": "9934774656"}
IMG = "https://images.unsplash.com/photo-{}?w=600&h=450&fit=crop&q=80"
# tên: (loại, giá, kcal, dị ứng, ảnh)
MENU = {
    "Phở bò tái": ("Món chính", 55000, 450, "", "1582878826629-29b7ad1cdc43"),
    "Burger bò phô mai": ("Món chính", 69000, 650, "gluten,sữa", "1568901346375-23c9450c58cd"),
    "Pizza Margherita": ("Món chính", 99000, 800, "gluten,sữa", "1513104890138-7c749659a591"),
    "Sushi tổng hợp": ("Món chính", 119000, 500, "hải sản", "1579871494447-9811cf80d66c"),
    "Salad bowl": ("Healthy", 59000, 320, "", "1546069901-ba9599a7e63c"),
    "Cà phê sữa đá": ("Đồ uống", 29000, 180, "sữa", "1461023058943-07fcbe16d735"),
    "Trà sữa trân châu": ("Đồ uống", 39000, 380, "sữa", "1558857563-b371033873b8"),
    "Nước cam ép": ("Đồ uống", 35000, 120, "", "1621506289937-a8e4df240d0b"),
    "Donut": ("Tráng miệng", 25000, 300, "gluten,sữa,trứng", "1551024601-bec78aea704b"),
}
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
    b.markdown(f"**Vietcombank**\n\nChủ TK: **{OWNER['name']}**\n\nSố TK:")
    b.code(OWNER["acc"], language=None)
    b.markdown(f"Số tiền: **{money(total)}**\n\nNội dung: **BV{oid}**")
    b.caption("Quét bằng app ngân hàng, MoMo hoặc ZaloPay. Quán xác nhận sau khi nhận tiền.")

def add(name):
    st.session_state.cart[name] = st.session_state.cart.get(name, 0) + 1
    st.toast(f"Đã thêm {name}")

def card(name, col, key):
    cat, price, kcal, allergy, img = MENU[name]
    with col.container(border=True):
        st.image(IMG.format(img), use_container_width=True)
        st.markdown(f"**{name}**  \n:red[**{money(price)}**] · {kcal} kcal")
        st.caption(f"Có: {allergy}" if allergy else "Không chứa dị ứng phổ biến đã khai báo")
        st.button("Thêm vào giỏ", key=key + name, on_click=add, args=(name,), use_container_width=True)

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
            grid(list(combo), "spin")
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
    total = sum(MENU[n][1] * q for n, q in cart.items())
    st.subheader(f"Tổng: {money(total)}")
    people = st.number_input("Chia tiền nhóm (số người)", 1, 20, 1)
    if people > 1:
        st.info(f"Mỗi người khoảng {money(-(-total // people))}")
    if not st.session_state.user:
        return st.warning("Đăng nhập ở thanh bên để đặt hàng.")
    method = st.radio("Thanh toán", ["Chuyển khoản / VietQR", "Tiền mặt khi nhận (COD)", "Trả tại quầy"])
    transfer = method.startswith("Chuyển")
    phone = st.text_input("Số điện thoại")
    address = st.text_input("Địa chỉ giao hàng (hoặc số bàn)")
    note = st.text_input("Ghi chú")
    bank = holder = account = ""
    if transfer:
        st.markdown("**Tài khoản của bạn** (dùng khi cần hoàn tiền)")
        bank = st.selectbox("Ngân hàng", bank_list(), index=None, placeholder="Chọn ngân hàng")
        holder = st.text_input("Tên chủ tài khoản").upper().strip()
        account = st.text_input("Số tài khoản").strip()
    if st.button("Đặt hàng", type="primary"):
        if not re.fullmatch(r"0\d{9}", phone) or not address.strip():
            st.error("Nhập số điện thoại 10 số và địa chỉ.")
        elif transfer and not (bank and holder and re.fullmatch(r"\d{6,19}", account)):
            st.error("Chọn ngân hàng, nhập tên và số tài khoản (6–19 chữ số).")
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

def reply(q):
    q = q.lower()
    if re.search("đơn|giao", q):
        o = db.orders(st.session_state.user) if st.session_state.user else []
        return f"Đơn BV{o[0]['id']}: {o[0]['status']}." if o else "Bạn đăng nhập và đặt đơn trước nhé."
    if re.search("thanh toán|chuyển khoản|qr", q):
        return "Quán nhận VietQR, chuyển khoản, COD và trả tại quầy."
    for n, v in MENU.items():
        if n.lower() in q:
            return f"{n}: {money(v[1])}, {v[2]} kcal. Dị ứng: {v[3] or 'chưa ghi nhận'}."
    m = re.search(r"(\d+)\s*(k|nghìn|ngàn)", q)
    if m:
        ok = [n for n, v in MENU.items() if v[1] <= int(m[1]) * 1000]
        return "Vừa túi tiền: " + (", ".join(ok) or "chưa có món nào")
    if re.search("healthy|giảm cân|ít calo", q):
        return "Ít calo nhất: " + ", ".join(sorted(MENU, key=lambda n: MENU[n][2])[:3])
    return "Bạn hỏi mình tên món, ngân sách (vd: 50k), món healthy, thanh toán hoặc đơn hàng nhé."

def page_chat():
    st.header("Trợ lý Bếp Việt")
    log = st.session_state.setdefault("chat", [("assistant", "Chào bạn, hôm nay muốn ăn gì?")])
    if q := st.chat_input("Ví dụ: có gì dưới 40k?"):
        log += [("user", q), ("assistant", reply(q))]
    for role, text in log:
        st.chat_message(role).text(text)

def page_admin():
    st.header("Quản trị")
    pw, real = st.text_input("Mật khẩu chủ quán", type="password"), db.secret("ADMIN_PASSWORD")
    if not real or not hmac.compare_digest(pw.encode(), real.encode()):
        return st.info("Nhập đúng ADMIN_PASSWORD (cấu hình trong Secrets).")
    rows = db.orders()
    if not rows:
        return st.info("Chưa có đơn.")
    df = pd.DataFrame(rows)
    st.metric("Doanh thu đã thu", money(int(df.loc[(df.paid == 1) & (df.status != "Đã hủy"), "total"].sum())))
    st.dataframe(df.drop(columns="acc_enc"), hide_index=True)
    o = st.selectbox("Cập nhật đơn", rows, format_func=lambda r: f"BV{r['id']} · {r['status']}")
    status = st.selectbox("Trạng thái", STATUS, index=STATUS.index(o["status"]), key=f"s{o['id']}")
    paid = st.checkbox("Đã nhận tiền", bool(o["paid"]), key=f"p{o['id']}")
    if st.button("Lưu"):
        db.update_order(o["id"], status, paid)
        st.rerun()
    if o["acc_enc"] and db.cipher() and st.checkbox("Xem số TK khách để hoàn tiền"):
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
</style>""", unsafe_allow_html=True)
db.init()
st.session_state.setdefault("cart", {})
st.session_state.setdefault("user", None)

with st.sidebar:
    st.title("Bếp Việt 🍜")
    pages = {"Thực đơn": page_menu, "Giỏ hàng": page_cart, "Đơn của tôi": page_orders,
             "Chatbot": page_chat, "Quản trị": page_admin}
    page = st.radio("Trang", list(pages), label_visibility="collapsed")
    st.caption(f"Trong giỏ: {sum(st.session_state.cart.values())} món")
    st.divider()
    if st.session_state.user:
        st.write(f"Xin chào, {st.session_state.user}")
        if st.button("Đăng xuất"):
            st.session_state.clear()
            st.rerun()
    else:
        u = st.text_input("Tên đăng nhập").strip()
        p = st.text_input("Mật khẩu", type="password")
        a, b = st.columns(2)
        signin, signup = a.button("Đăng nhập"), b.button("Đăng ký")
        if signin or signup:
            err = db.register(u, p) if signup else db.login(u, p)
            if err:
                st.error(err)
            else:
                st.session_state.user = u
                st.rerun()
pages[page]()
