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

SQLite (tài khoản quản trị là `admin`; chỉ dùng demo/local hoặc môi trường có ổ đĩa bền vững):

    DB_BACKEND = "sqlite"
    ADMIN_PASSWORD = "mat-khau-manh"
    SECRET_KEY = "chuoi-ngau-nhien-dai"
    # Tùy chọn: đường dẫn file SQLite
    SQLITE_PATH = "bepviet.db"

Bật chatbot AI Gemini (tùy chọn, giữ chatbot dự phòng nếu API lỗi):

    GOOGLE_API_KEY = "..."  # hoặc GEMINI_API_KEY
    GEMINI_MODEL = "gemini-2.5-flash"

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
- Supabase là backend mặc định. Chỉ chọn SQLite bằng DB_BACKEND = "sqlite"; hai backend dùng hai kho dữ liệu riêng, không tự đồng bộ hoặc di chuyển dữ liệu.
- SQLite trên Streamlit Cloud có thể mất dữ liệu khi app khởi động lại hoặc đổi máy; chỉ dùng demo nếu chấp nhận dữ liệu thử nghiệm, hoặc cấu hình SQLITE_PATH tới ổ đĩa bền vững được nền tảng hỗ trợ.
- Chatbot AI chỉ nhận câu hỏi chung và thông tin thực đơn công khai. Tra cứu đơn hàng vẫn xử lý cục bộ theo tài khoản đã đăng nhập; chatbot không tự sửa đơn, hủy đơn hoặc xác nhận thanh toán.
- Không commit API key hoặc Secrets lên GitHub.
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
