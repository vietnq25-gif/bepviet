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


## Đăng nhập bằng Google / Facebook (tùy chọn)
Không cấu hình thì nút không hiện. Facebook đi qua Auth0 (bật Facebook trong Social Connections).

    [auth]
    redirect_uri = "https://<app>.streamlit.app/oauth2callback"
    cookie_secret = "chuoi-ngau-nhien-dai"

    [auth.google]
    client_id = "..."
    client_secret = "..."
    server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

    [auth.auth0]
    client_id = "..."
    client_secret = "..."
    server_metadata_url = "https://<tenant>.auth0.com/.well-known/openid-configuration"

Đặt khối `[auth]` ở CUỐI file secrets, sau các dòng khác.

## Chatbot AI (tùy chọn)
Thêm vào Secrets, phía TRÊN khối `[auth]`. Không có key thì chatbot trả lời theo luật.

    GEMINI_API_KEY = "..."
    GEMINI_MODEL = "gemini-3.5-flash-lite"   # tùy chọn
