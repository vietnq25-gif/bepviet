# Bếp Việt - app đặt đồ ăn thức uống (Streamlit)

Database: Supabase (mặc định, lưu lâu dài) hoặc SQLite (chạy máy / demo môn học).

## Chạy máy
    pip install -r requirements.txt
    streamlit run app.py

## Secrets (`.streamlit/secrets.toml`, KHÔNG đưa lên GitHub)
Supabase:

    SUPABASE_URL = "https://<project>.supabase.co"
    SUPABASE_SECRET_KEY = "sb_secret_..."
    SECRET_KEY = "chuoi-ngau-nhien-dai"

SQLite (tài khoản quản trị là `admin`):

    DB_BACKEND = "sqlite"
    ADMIN_PASSWORD = "mat-khau-manh"
    SECRET_KEY = "chuoi-ngau-nhien-dai"

Nhận chuyển khoản VietQR:

    BANK_CODE = "..."
    BANK_DISPLAY_NAME = "..."
    BANK_ACCOUNT_NAME = "..."
    BANK_ACCOUNT_NUMBER = "..."

Số điện thoại chatbot đưa cho khách (tùy chọn):

    SHOP_PHONE = "..."

## Deploy
share.streamlit.io → Create app → chọn repo, file `app.py` → Advanced settings → dán secrets → Deploy.

## Lưu ý
- SQLite trên Streamlit Cloud có thể mất dữ liệu khi app khởi động lại.
- QR không tự xác nhận tiền về: Admin kiểm tra app ngân hàng rồi đánh dấu trong trang Quản trị.
