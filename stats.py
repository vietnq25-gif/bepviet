"""Sales figures for the admin dashboard, computed from order rows."""
import re

import pandas as pd

ITEM = re.compile(r"(.+?) x(\d+)(?:, |$)")


def summarize(rows):
    df = pd.DataFrame(rows)
    local = pd.to_datetime(df["created_at"], utc=True, format="ISO8601").dt.tz_convert("Asia/Ho_Chi_Minh")
    df["Ngày"] = local.dt.strftime("%Y-%m-%d")
    cancelled = df["status"] == "Đã hủy"
    collected = df[(df["paid"] == 1) & ~cancelled]
    sold = pd.DataFrame(
        [(name, int(qty)) for text in df.loc[~cancelled, "items"] for name, qty in ITEM.findall(text)],
        columns=["Món", "Số phần"])
    return {
        "orders": len(df),
        "revenue": int(collected["total"].sum()),
        "average": int(collected["total"].mean()) if len(collected) else 0,
        "cancel_rate": float(cancelled.mean()),
        "daily": collected.groupby("Ngày")["total"].sum().rename("Doanh thu (đ)"),
        "top": sold.groupby("Món")["Số phần"].sum().nlargest(5),
    }
