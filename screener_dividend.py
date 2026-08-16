from vnstock import Vnstock
from vnstock.explorer.vci.company import Company

import sqlite3
from datetime import datetime
from pathlib import Path
import pandas as pd
import re
import time


# ============================================================
# CHIẾN LƯỢC 3
# CỔ TỨC TIỀN MẶT
# ============================================================

DB_FILE = "stock_data.db"

# Dividend Yield tối thiểu
DIVIDEND_YIELD_MIN = 5.0

# Nghỉ giữa các mã
REQUEST_DELAY = 4.5

# File kết quả
OUTPUT_FILE = "ket_qua_loc_co_tuc.xlsx"


# ============================================================
# NĂM CỔ TỨC
# ============================================================

CURRENT_YEAR = datetime.now().year

# Ví dụ:
# 2026 -> xét năm 2025
DIVIDEND_YEAR = (
    CURRENT_YEAR - 1
)

YEAR_START = pd.Timestamp(
    f"{DIVIDEND_YEAR}-01-01"
)

YEAR_END = pd.Timestamp(
    f"{DIVIDEND_YEAR}-12-31"
)


# ============================================================
# CAMEL CASE -> SNAKE CASE
# ============================================================

def camel_to_snake(name):

    name = re.sub(
        r"([A-Z]+)([A-Z][a-z])",
        r"\1_\2",
        str(name)
    )

    name = re.sub(
        r"([a-z0-9])([A-Z])",
        r"\1_\2",
        name
    )

    return name.lower()


# ============================================================
# LẤY TOÀN BỘ MÃ TỪ DATABASE
# ============================================================

def load_symbols():

    if not Path(DB_FILE).exists():

        raise FileNotFoundError(
            f"Không tìm thấy {DB_FILE}"
        )

    conn = sqlite3.connect(
        DB_FILE
    )

    try:

        df = pd.read_sql_query(
            """
            SELECT DISTINCT symbol
            FROM daily_prices
            """,
            conn
        )

    finally:

        conn.close()

    if df.empty:

        raise ValueError(
            "Database không có mã."
        )

    symbols = (
        df["symbol"]
        .astype(str)
        .str.upper()
        .str.strip()
        .drop_duplicates()
        .tolist()
    )

    return symbols


# ============================================================
# LẤY GIÁ GẦN NHẤT TỪ DATABASE
# ============================================================

def get_latest_db_price(
    symbol
):

    conn = sqlite3.connect(
        DB_FILE
    )

    try:

        df = pd.read_sql_query(
            """
            SELECT
                close,
                time
            FROM daily_prices
            WHERE symbol = ?
            ORDER BY time DESC
            LIMIT 1
            """,
            conn,
            params=[symbol]
        )

    finally:

        conn.close()

    if df.empty:

        return None

    price = pd.to_numeric(
        df.iloc[0]["close"],
        errors="coerce"
    )

    if pd.isna(price):

        return None

    # Giá trong DB thường là nghìn đồng
    # nếu giá VNM = 61.6
    #
    # Nếu dữ liệu đã là đồng thì không nhân.
    #
    if float(price) < 1000:

        return float(price) * 1000

    return float(price)


# ============================================================
# LẤY GIÁ INTRADAY
# ============================================================

def get_current_price(symbol):

    try:

        stock = Vnstock().stock(
            symbol=symbol,
            source="VCI"
        )

        df = stock.quote.intraday()

        if (
            df is None
            or df.empty
        ):

            return None

        if "price" not in df.columns:

            return None

        df["price"] = pd.to_numeric(
            df["price"],
            errors="coerce"
        )

        df = df.dropna(
            subset=["price"]
        )

        if df.empty:

            return None

        # VCI trả nghìn đồng/cp
        price = float(
            df.iloc[-1]["price"]
        )

        return price * 1000

    except Exception as e:

        print(
            f"  ⚠️ Không lấy được giá live "
            f"{symbol}: {e}"
        )

        return None


# ============================================================
# LẤY CỔ TỨC
# ============================================================

def get_dividend_history(
    symbol
):

    try:

        company = Company(
            symbol=symbol,
            show_log=False
        )

        from_date = (
            f"{DIVIDEND_YEAR}0101"
        )

        to_date = (
            f"{DIVIDEND_YEAR}1231"
        )

        data = company._fetch_events(
            event_codes="DIV",
            from_date=from_date,
            to_date=to_date,
            page=0,
            size=100
        )

        if not data:

            return pd.DataFrame()

        df = pd.DataFrame(
            data
        )

        if df.empty:

            return pd.DataFrame()

        # ----------------------------------------------------
        # Chuẩn hóa tên cột
        # ----------------------------------------------------

        df.columns = [
            camel_to_snake(col)
            for col in df.columns
        ]

        # ----------------------------------------------------
        # Chỉ lấy DIV
        # ----------------------------------------------------

        if "event_code" in df.columns:

            df = df[
                df["event_code"]
                .astype(str)
                .str.upper()
                .eq("DIV")
            ].copy()

        # ----------------------------------------------------
        # Kiểm tra cột
        # ----------------------------------------------------

        required = [
            "value_per_share",
            "exright_date"
        ]

        for col in required:

            if col not in df.columns:

                return pd.DataFrame()

        # ----------------------------------------------------
        # Chuẩn hóa kiểu
        # ----------------------------------------------------

        df["value_per_share"] = (
            pd.to_numeric(
                df["value_per_share"],
                errors="coerce"
            )
        )

        df["exright_date"] = (
            pd.to_datetime(
                df["exright_date"],
                errors="coerce"
            )
        )

        df = df.dropna(
            subset=[
                "value_per_share",
                "exright_date"
            ]
        )

        # ----------------------------------------------------
        # CỰC KỲ QUAN TRỌNG
        #
        # Chỉ xét ngày KHQ trong năm.
        #
        # Không dùng:
        # - payout_date
        # - public_date
        # - TTM
        # ----------------------------------------------------

        df = df[
            (
                df["exright_date"]
                >= YEAR_START
            )
            &
            (
                df["exright_date"]
                <= YEAR_END
            )
        ].copy()

        return df

    except Exception as e:

        error_text = str(e)

        if (
            "Rate Limit"
            in error_text
            or
            "rate limit"
            in error_text.lower()
            or
            "429"
            in error_text
        ):

            print()
            print(
                "⚠️ RATE LIMIT API"
            )

            return None

        print(
            f"  ❌ Lỗi cổ tức "
            f"{symbol}: {e}"
        )

        return pd.DataFrame()


# ============================================================
# MAIN
# ============================================================

print()
print("=" * 80)
print("TRANG 3 - BỘ LỌC CỔ TỨC")
print("=" * 80)

print()
print(
    f"Năm hiện tại : "
    f"{CURRENT_YEAR}"
)

print(
    f"Năm xét      : "
    f"{DIVIDEND_YEAR}"
)

print(
    "Cách tính    : Tổng cổ tức tiền mặt "
    "có exright_date trong năm"
)

print(
    f"Yield        : > {DIVIDEND_YIELD_MIN}%"
)

print()
print(
    "Đây là bộ lọc ĐỘC LẬP."
)

print(
    "Không đọc kết quả Trang 1."
)

print(
    "Không đọc kết quả Trang 2."
)

print("=" * 80)


# ============================================================
# LOAD SYMBOL
# ============================================================

try:

    symbols = load_symbols()

except Exception as e:

    print(
        f"❌ LỖI: {e}"
    )

    raise SystemExit


print()
print(
    f"TỔNG SỐ MÃ TRONG DATABASE: "
    f"{len(symbols)}"
)

print("=" * 80)


# ============================================================
# CHẠY
# ============================================================

results = []

checked_count = 0
dividend_count_symbols = 0
price_count = 0
passed_count = 0


for index, symbol in enumerate(
    symbols,
    start=1
):

    print()
    print(
        "=" * 80
    )

    print(
        f"[{index}/{len(symbols)}] "
        f"ĐANG KIỂM TRA: {symbol}"
    )

    print(
        "=" * 80
    )

    checked_count += 1

    # ========================================================
    # 1. CỔ TỨC
    # ========================================================

    print(
        "1. ĐANG LẤY CỔ TỨC..."
    )

    dividend_df = (
        get_dividend_history(
            symbol
        )
    )

    # Rate limit
    if dividend_df is None:

        print()
        print(
            "⏸️ API đạt Rate Limit."
        )

        print(
            "Dừng chương trình để "
            "không làm mất dữ liệu."
        )

        break

    # --------------------------------------------------------
    # Không có cổ tức
    # --------------------------------------------------------

    if dividend_df.empty:

        print(
            f"  → Không có cổ tức "
            f"trong {DIVIDEND_YEAR}"
        )

        results.append({
            "Mã": symbol,
            "Giá hiện tại": None,
            f"Cổ tức {DIVIDEND_YEAR}": 0,
            "Số lần trả": 0,
            "Dividend Yield": 0,
            "Kết quả": "KHÔNG ĐẠT"
        })

        time.sleep(
            REQUEST_DELAY
        )

        continue

    dividend_count_symbols += 1

    # ========================================================
    # 2. TỔNG CỔ TỨC
    # ========================================================

    total_dividend = float(
        dividend_df[
            "value_per_share"
        ].sum()
    )

    number_of_payments = len(
        dividend_df
    )

    print(
        f"  Tổng cổ tức "
        f"{DIVIDEND_YEAR}: "
        f"{total_dividend:,.0f} đ/cp"
    )

    print(
        f"  Số lần trả: "
        f"{number_of_payments}"
    )

    # --------------------------------------------------------
    # Hiển thị từng khoản
    # --------------------------------------------------------

    for _, row in (
        dividend_df
        .sort_values(
            "exright_date"
        )
        .iterrows()
    ):

        print(
            f"     "
            f"{row['exright_date'].strftime('%Y-%m-%d')}"
            f" | "
            f"{float(row['value_per_share']):,.0f}"
            f" đ/cp"
        )

    # ========================================================
    # 3. GIÁ
    # ========================================================

    print()
    print(
        "2. ĐANG LẤY GIÁ..."
    )

    # Ưu tiên giá live
    current_price = (
        get_current_price(
            symbol
        )
    )

    # Nếu API giá lỗi,
    # dùng giá gần nhất trong DB
    if current_price is None:

        current_price = (
            get_latest_db_price(
                symbol
            )
        )

        if current_price is not None:

            print(
                f"  → Dùng giá gần nhất DB: "
                f"{current_price:,.0f}"
            )

    if current_price is None:

        print(
            "  ❌ Không có giá"
        )

        results.append({
            "Mã": symbol,
            "Giá hiện tại": None,
            f"Cổ tức {DIVIDEND_YEAR}":
                total_dividend,
            "Số lần trả":
                number_of_payments,
            "Dividend Yield":
                None,
            "Kết quả":
                "KHÔNG ĐỦ DỮ LIỆU"
        })

        time.sleep(
            REQUEST_DELAY
        )

        continue

    price_count += 1

    print(
        f"  Giá: "
        f"{current_price:,.0f} đ/cp"
    )

    # ========================================================
    # 4. DIVIDEND YIELD
    # ========================================================

    dividend_yield = (
        total_dividend
        / current_price
        * 100
    )

    passed = (
        dividend_yield
        > DIVIDEND_YIELD_MIN
    )

    if passed:

        passed_count += 1

    print(
        f"  Dividend Yield: "
        f"{dividend_yield:.2f}%"
    )

    print(
        f"  Ngưỡng: "
        f"> {DIVIDEND_YIELD_MIN}%"
    )

    print(
        "  KẾT QUẢ: "
        f"{'✅ ĐẠT' if passed else '❌ KHÔNG ĐẠT'}"
    )

    # ========================================================
    # 5. LƯU
    # ========================================================

    results.append({
        "Mã": symbol,
        "Giá hiện tại":
            current_price,
        f"Cổ tức {DIVIDEND_YEAR}":
            total_dividend,
        "Số lần trả":
            number_of_payments,
        "Dividend Yield":
            dividend_yield,
        "Kết quả":
            "ĐẠT"
            if passed
            else
            "KHÔNG ĐẠT"
    })

    # ========================================================
    # RATE DELAY
    # ========================================================

    if index < len(symbols):

        print()
        print(
            f"⏳ Nghỉ "
            f"{REQUEST_DELAY} giây..."
        )

        time.sleep(
            REQUEST_DELAY
        )


# ============================================================
# DATAFRAME
# ============================================================

result_df = pd.DataFrame(
    results
)

if result_df.empty:

    result_df = pd.DataFrame(
        columns=[
            "Mã",
            "Giá hiện tại",
            f"Cổ tức {DIVIDEND_YEAR}",
            "Số lần trả",
            "Dividend Yield",
            "Kết quả"
        ]
    )


# ============================================================
# SẮP XẾP
# ============================================================

if not result_df.empty:

    result_df["_pass"] = (
        result_df["Kết quả"]
        == "ĐẠT"
    )

    result_df = (
        result_df
        .sort_values(
            [
                "_pass",
                "Dividend Yield"
            ],
            ascending=[
                False,
                False
            ],
            na_position="last"
        )
        .drop(
            columns="_pass"
        )
        .reset_index(
            drop=True
        )
    )


passed_df = result_df[
    result_df["Kết quả"]
    == "ĐẠT"
].copy()


# ============================================================
# TỔNG KẾT
# ============================================================

print()
print("=" * 80)
print(
    f"TỔNG KẾT TRANG 3 - "
    f"CỔ TỨC NĂM {DIVIDEND_YEAR}"
)
print("=" * 80)

print()
print(
    f"Tổng số mã trong DB : "
    f"{len(symbols)}"
)

print(
    f"Số mã đã kiểm tra   : "
    f"{checked_count}"
)

print(
    f"Số mã có cổ tức     : "
    f"{dividend_count_symbols}"
)

print(
    f"Số mã có giá        : "
    f"{price_count}"
)

print(
    f"Số mã đạt           : "
    f"{passed_count}"
)


# ============================================================
# CÁC MÃ ĐẠT
# ============================================================

print()
print("=" * 80)
print("CÁC MÃ ĐẠT BỘ LỌC CỔ TỨC")
print("=" * 80)

if passed_df.empty:

    print(
        "Không có mã nào đạt."
    )

else:

    for _, row in (
        passed_df.iterrows()
    ):

        print(
            f"{row['Mã']:>6} | "
            f"Giá: "
            f"{row['Giá hiện tại']:>10,.0f} | "
            f"Cổ tức: "
            f"{row[f'Cổ tức {DIVIDEND_YEAR}']:>8,.0f} | "
            f"Số lần: "
            f"{row['Số lần trả']} | "
            f"Yield: "
            f"{row['Dividend Yield']:.2f}%"
        )


# ============================================================
# LƯU EXCEL
# ============================================================

result_df.to_excel(
    OUTPUT_FILE,
    index=False
)

print()
print(
    f"Đã lưu file: "
    f"{OUTPUT_FILE}"
)

print()
print("=" * 80)
print("HOÀN TẤT TRANG 3")
print("=" * 80)