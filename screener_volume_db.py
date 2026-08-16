import sqlite3
import pandas as pd


# ============================================================
# CẤU HÌNH
# ============================================================

DB_FILE = "stock_data.db"

MIN_WEEK_VOLUME = 1_000_000

GROWTH_THRESHOLD = 0.30

MA9_WEEK = 9

OUTPUT_FILE = "ket_qua_trang_1_thanh_khoan.xlsx"


# ============================================================
# ĐỌC DATABASE
# ============================================================

def load_data():

    conn = sqlite3.connect(DB_FILE)

    df = pd.read_sql_query(
        """
        SELECT
            symbol,
            time,
            open,
            high,
            low,
            close,
            volume
        FROM daily_prices
        """,
        conn
    )

    conn.close()

    if df.empty:

        raise ValueError(
            "Database không có dữ liệu."
        )

    df["time"] = pd.to_datetime(
        df["time"]
    )

    df = df.sort_values(
        ["symbol", "time"]
    )

    return df


# ============================================================
# TÍNH THANH KHOẢN TUẦN + MA9 TUẦN
# ============================================================

def calculate_weekly(symbol_df):

    symbol = symbol_df[
        "symbol"
    ].iloc[0]

    df = symbol_df.copy()

    df = df.sort_values(
        "time"
    )

    # --------------------------------------------------------
    # W-FRI
    # Thứ 2 -> Thứ 6 = một tuần
    # --------------------------------------------------------

    df["week"] = (
        df["time"]
        .dt
        .to_period("W-FRI")
    )

    # --------------------------------------------------------
    # DỮ LIỆU TUẦN
    # --------------------------------------------------------

    weekly = (
        df.groupby("week")
        .agg(
            volume=("volume", "sum"),
            close=("close", "last"),
        )
        .sort_index()
    )

    # --------------------------------------------------------
    # Cần ít nhất:
    # 1 tuần hiện tại
    # + 5 tuần trước
    # + đủ 9 tuần để tính MA9
    # --------------------------------------------------------

    if len(weekly) < 9:

        return None

    # --------------------------------------------------------
    # TUẦN HIỆN TẠI
    # --------------------------------------------------------

    current_week = weekly.index[-1]

    current_volume = float(
        weekly.iloc[-1]["volume"]
    )

    current_price = float(
        weekly.iloc[-1]["close"]
    )

    # --------------------------------------------------------
    # MA9 TUẦN
    #
    # MA9 = trung bình giá đóng cửa
    # của 9 tuần gần nhất, bao gồm tuần hiện tại
    # --------------------------------------------------------

    ma9_week = float(
        weekly["close"]
        .rolling(MA9_WEEK)
        .mean()
        .iloc[-1]
    )

    # --------------------------------------------------------
    # 5 TUẦN TRƯỚC
    # --------------------------------------------------------

    previous_5_weeks = (
        weekly["volume"]
        .iloc[-6:-1]
    )

    average_5_weeks = float(
        previous_5_weeks.mean()
    )

    # --------------------------------------------------------
    # % TĂNG / GIẢM THANH KHOẢN
    # --------------------------------------------------------

    if average_5_weeks == 0:

        growth = 0

    else:

        growth = (
            current_volume
            / average_5_weeks
        ) - 1

    # --------------------------------------------------------
    # ĐIỀU KIỆN 1
    # --------------------------------------------------------

    condition_volume = (
        current_volume
        > MIN_WEEK_VOLUME
    )

    # --------------------------------------------------------
    # ĐIỀU KIỆN 2
    # --------------------------------------------------------

    condition_growth = (
        growth
        > GROWTH_THRESHOLD
    )

    # --------------------------------------------------------
    # ĐIỀU KIỆN 3
    # GIÁ > MA9 TUẦN
    # --------------------------------------------------------

    condition_ma9 = (
        current_price
        > ma9_week
    )

    # --------------------------------------------------------
    # TỔNG KẾT
    # CẢ 3 ĐIỀU KIỆN PHẢI ĐẠT
    # --------------------------------------------------------

    passed = (
        condition_volume
        and condition_growth
        and condition_ma9
    )

    return {

        "symbol": symbol,

        "current_week":
            str(current_week),

        "current_price":
            current_price,

        "ma9_week":
            ma9_week,

        "current_volume":
            current_volume,

        "average_5_weeks":
            average_5_weeks,

        "growth":
            growth,

        "volume_condition":
            condition_volume,

        "growth_condition":
            condition_growth,

        "ma9_condition":
            condition_ma9,

        "passed":
            passed,
    }


# ============================================================
# MAIN
# ============================================================

print()

print("=" * 80)

print(
    "          BỘ LỌC THANH KHOẢN TUẦN - DATABASE"
)

print("=" * 80)

print()

print(
    "Nguồn dữ liệu : stock_data.db"
)

print(
    "Điều kiện 1   : Volume tuần > 1.000.000 cổ"
)

print(
    "Điều kiện 2   : Volume tuần > TB 5 tuần trước ít nhất 30%"
)

print(
    "Điều kiện 3   : Giá hiện tại > MA9 tuần"
)

print()

print(
    "Không gọi API Vnstock."
)

print("=" * 80)


# ============================================================
# ĐỌC DỮ LIỆU
# ============================================================

try:

    df = load_data()

except Exception as e:

    print()

    print(
        f"❌ LỖI: {e}"
    )

    print()

    raise SystemExit


# ============================================================
# DANH SÁCH MÃ
# ============================================================

symbols = (
    df["symbol"]
    .drop_duplicates()
    .tolist()
)

print()

print(
    f"Tổng số mã trong database: "
    f"{len(symbols)}"
)

print("=" * 80)


# ============================================================
# CHẠY BỘ LỌC
# ============================================================

results = []


for index, symbol in enumerate(
    symbols,
    start=1
):

    print()

    print(
        f"[{index}/{len(symbols)}] "
        f"ĐANG KIỂM TRA: {symbol}"
    )

    symbol_df = df[
        df["symbol"] == symbol
    ]

    result = calculate_weekly(
        symbol_df
    )

    if result is None:

        print(
            "  → Không đủ dữ liệu để tính."
        )

        continue

    results.append(
        result
    )

    print(
        f"  Giá hiện tại : "
        f"{result['current_price']:,.2f}"
    )

    print(
        f"  MA9 tuần     : "
        f"{result['ma9_week']:,.2f}"
    )

    print(
        f"  Volume tuần  : "
        f"{result['current_volume']:,.0f}"
    )

    print(
        f"  TB 5 tuần    : "
        f"{result['average_5_weeks']:,.0f}"
    )

    print(
        f"  Tăng trưởng  : "
        f"{result['growth']:.2%}"
    )

    print(
        f"  Volume > 1M  : "
        f"{'ĐẠT' if result['volume_condition'] else 'KHÔNG ĐẠT'}"
    )

    print(
        f"  Tăng > 30%   : "
        f"{'ĐẠT' if result['growth_condition'] else 'KHÔNG ĐẠT'}"
    )

    print(
        f"  Giá > MA9    : "
        f"{'ĐẠT' if result['ma9_condition'] else 'KHÔNG ĐẠT'}"
    )

    print(
        f"  KẾT QUẢ      : "
        f"{'✅ ĐẠT' if result['passed'] else '❌ KHÔNG ĐẠT'}"
    )


# ============================================================
# DATAFRAME
# ============================================================

result_df = pd.DataFrame(
    results
)


# ============================================================
# ĐỔI TÊN CỘT ĐỂ ĐẸP TRÊN EXCEL
# ============================================================

if not result_df.empty:

    result_df = result_df.rename(
        columns={

            "symbol":
                "Mã",

            "current_week":
                "Tuần hiện tại",

            "current_price":
                "Giá hiện tại",

            "ma9_week":
                "MA9 tuần",

            "current_volume":
                "Thanh khoản tuần",

            "average_5_weeks":
                "TB 5 tuần trước",

            "growth":
                "Tăng trưởng",

            "volume_condition":
                "Volume > 1 triệu",

            "growth_condition":
                "Tăng > 30%",

            "ma9_condition":
                "Giá > MA9",

            "passed":
                "Kết quả",
        }
    )

    result_df[
        "Volume > 1 triệu"
    ] = result_df[
        "Volume > 1 triệu"
    ].apply(
        lambda x:
            "ĐẠT"
            if x
            else "KHÔNG ĐẠT"
    )

    result_df[
        "Tăng > 30%"
    ] = result_df[
        "Tăng > 30%"
    ].apply(
        lambda x:
            "ĐẠT"
            if x
            else "KHÔNG ĐẠT"
    )

    result_df[
        "Giá > MA9"
    ] = result_df[
        "Giá > MA9"
    ].apply(
        lambda x:
            "ĐẠT"
            if x
            else "KHÔNG ĐẠT"
    )

    result_df[
        "Kết quả"
    ] = result_df[
        "Kết quả"
    ].apply(
        lambda x:
            "ĐẠT"
            if x
            else "KHÔNG ĐẠT"
    )


# ============================================================
# CÁC MÃ ĐẠT
# ============================================================

if not result_df.empty:

    passed_df = result_df[
        result_df["Kết quả"]
        == "ĐẠT"
    ].copy()

else:

    passed_df = pd.DataFrame()


# ============================================================
# SẮP XẾP
# ============================================================

if not passed_df.empty:

    passed_df = (
        passed_df
        .sort_values(
            "Tăng trưởng",
            ascending=False
        )
        .reset_index(
            drop=True
        )
    )


# ============================================================
# HIỂN THỊ KẾT QUẢ
# ============================================================

print()

print("=" * 80)

print(
    "CÁC MÃ ĐẠT CẢ 3 ĐIỀU KIỆN"
)

print("=" * 80)

print()

if passed_df.empty:

    print(
        "Không có mã nào đạt cả 3 điều kiện."
    )

else:

    for _, row in passed_df.iterrows():

        print(
            f"{row['Mã']:>6} | "
            f"Giá: {row['Giá hiện tại']:>10,.2f} | "
            f"MA9: {row['MA9 tuần']:>10,.2f} | "
            f"Volume: {row['Thanh khoản tuần']:>12,.0f} | "
            f"Tăng: {row['Tăng trưởng']:>8.2%}"
        )


# ============================================================
# TỔNG KẾT
# ============================================================

print()

print("=" * 80)

print(
    f"TỔNG SỐ MÃ ĐÃ KIỂM TRA : "
    f"{len(result_df)}"
)

print(
    f"SỐ MÃ ĐẠT CẢ 3 ĐIỀU KIỆN: "
    f"{len(passed_df)}"
)

print("=" * 80)


# ============================================================
# LƯU EXCEL
# ============================================================

with pd.ExcelWriter(
    OUTPUT_FILE,
    engine="openpyxl"
) as writer:

    result_df.to_excel(
        writer,
        sheet_name="Tất cả",
        index=False
    )

    passed_df.to_excel(
        writer,
        sheet_name="Mã đạt",
        index=False
    )


print()

print(
    f"Đã lưu file: {OUTPUT_FILE}"
)

print()

print("=" * 80)

print(
    "HOÀN TẤT TRANG 1"
)

print("=" * 80)