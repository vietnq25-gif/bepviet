# Bếp Việt - app đặt đồ ăn thức uống (Streamlit + SQLite)

## Chạy máy
    pip install -r requirements.txt
    streamlit run app.py

Tạo `.streamlit/secrets.toml` (KHÔNG đưa lên GitHub):

    ADMIN_PASSWORD = "mat-khau-manh-cua-ban"
    SECRET_KEY = "chuoi-ngau-nhien-dai"

## Đưa lên GitHub (tạo repo trống trước)
    git init
    git add .
    git commit -m "Bep Viet app"
    git branch -M main
    git remote add origin https://github.com/<username>/bepviet.git
    git push -u origin main

## Deploy
share.streamlit.io → Create app → chọn repo, file `app.py` → Advanced settings → dán 2 dòng secrets → Deploy.

## Lưu ý
- SQLite trên Streamlit Cloud có thể mất dữ liệu khi app khởi động lại. Chạy thật nên dùng Postgres (Supabase/Neon).
- QR không tự xác nhận tiền về: chủ quán kiểm tra app ngân hàng rồi đánh dấu trong trang Quản trị.
