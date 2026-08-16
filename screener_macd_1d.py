import sqlite3
import pandas as pd
from pathlib import Path
from vnstock import Vnstock


# ============================================================
# CHIẾN LƯỢC 2
# PHÂN KỲ DƯƠNG MACD
# ============================================================

DB_FILE = "stock_data.db"

# ============================================================
# KHUNG THỜI GIAN
# ============================================================
#
# "1D" = ngày
# "1H" = 1 giờ
#
# CHỈ ĐỔI DÒNG NÀY KHI MUỐN ĐỔI KHUNG.
#
TIMEFRAME = "1D"


# ============================================================
# MACD
# ============================================================

FAST = 12
SLOW = 26
SIGNAL = 9


# ============================================================
# ĐIỀU KIỆN PHÂN KỲ
# ============================================================

# Đáy mới phải ở T-2 hoặc T-3
RECENT_OFFSETS = [2, 3]

# Hai đáy cách nhau tối thiểu
MIN_DISTANCE = 5

# Tìm đáy cũ trong 180 ngày
LOOKBACK_DAYS = 180

# Độ rộng pivot
PIVOT_WINDOW = 3

# MACD sau đáy mới phải đi lên ít nhất 1 nến
MACD_RISE_BARS = 1

# MACD tại đáy mới phải cao hơn đáy cũ
# và giá phải thấp hơn đáy cũ.


# ============================================================
# ĐỌC DANH SÁCH MÃ
# ============================================================

def load_symbols():

    if not Path(DB_FILE).exists():
        raise FileNotFoundError(
            f"Không tìm thấy {DB_FILE}"
        )

    conn = sqlite3.connect(DB_FILE)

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
            "Database không có mã cổ phiếu."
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
# ĐỌC DỮ LIỆU 1D TỪ DATABASE
# ============================================================

def load_daily_data():

    conn = sqlite3.connect(DB_FILE)

    try:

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

    finally:

        conn.close()

    if df.empty:
        raise ValueError(
            "Database không có dữ liệu."
        )

    df["symbol"] = (
        df["symbol"]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    df["time"] = pd.to_datetime(
        df["time"],
        errors="coerce"
    )

    for col in [
        "open",
        "high",
        "low",
        "close",
        "volume"
    ]:

        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        )

    df = df.dropna(
        subset=[
            "symbol",
            "time",
            "low",
            "close"
        ]
    )

    return df


# ============================================================
# LẤY DỮ LIỆU 1H
# ============================================================

def load_hourly_data(symbol):

    try:

        stock = Vnstock().stock(
            symbol=symbol,
            source="VCI"
        )

        df = stock.quote.history(
            start=(
                pd.Timestamp.now()
                - pd.Timedelta(days=60)
            ).strftime("%Y-%m-%d"),
            end=(
                pd.Timestamp.now()
                + pd.Timedelta(days=1)
            ).strftime("%Y-%m-%d"),
            interval="1H"
        )

        if df is None or df.empty:
            return pd.DataFrame()

        df["time"] = pd.to_datetime(
            df["time"],
            errors="coerce"
        )

        for col in [
            "open",
            "high",
            "low",
            "close",
            "volume"
        ]:

            if col in df.columns:

                df[col] = pd.to_numeric(
                    df[col],
                    errors="coerce"
                )

        df = df.dropna(
            subset=[
                "time",
                "low",
                "close"
            ]
        )

        df = df.sort_values(
            "time"
        ).reset_index(
            drop=True
        )

        return df

    except Exception as e:

        print(
            f"  ❌ Lỗi lấy 1H {symbol}: {e}"
        )

        return pd.DataFrame()


# ============================================================
# TÍNH MACD
# ============================================================

def calculate_macd(df):

    df = df.copy()

    ema_fast = (
        df["close"]
        .ewm(
            span=FAST,
            adjust=False
        )
        .mean()
    )

    ema_slow = (
        df["close"]
        .ewm(
            span=SLOW,
            adjust=False
        )
        .mean()
    )

    df["macd"] = (
        ema_fast - ema_slow
    )

    df["signal"] = (
        df["macd"]
        .ewm(
            span=SIGNAL,
            adjust=False
        )
        .mean()
    )

    return df


# ============================================================
# TÌM PIVOT GIÁ
# ============================================================

def find_price_pivots(df):

    pivots = []

    w = PIVOT_WINDOW

    for i in range(
        w,
        len(df) - w
    ):

        current = df.iloc[i]["low"]

        left = df.iloc[
            i-w:i
        ]["low"]

        right = df.iloc[
            i+1:i+w+1
        ]["low"]

        if (
            current <= left.min()
            and
            current <= right.min()
        ):

            pivots.append(i)

    return pivots


# ============================================================
# TÌM MACD PIVOT
# ============================================================

def find_macd_pivots(df):

    pivots = []

    w = PIVOT_WINDOW

    for i in range(
        w,
        len(df) - w
    ):

        current = df.iloc[i]["macd"]

        left = df.iloc[
            i-w:i
        ]["macd"]

        right = df.iloc[
            i+1:i+w+1
        ]["macd"]

        if (
            current <= left.min()
            and
            current <= right.min()
        ):

            pivots.append(i)

    return pivots


# ============================================================
# PHÂN TÍCH MỘT MÃ
# ============================================================

def analyze_symbol(
    symbol,
    symbol_df
):

    df = symbol_df.copy()

    df = df.sort_values(
        "time"
    ).reset_index(
        drop=True
    )

    if len(df) < 60:
        return None

    df = calculate_macd(df)

    latest_index = len(df) - 1

    latest_date = df.loc[
        latest_index,
        "time"
    ]

    # ========================================================
    # TÌM ĐÁY MỚI
    # ========================================================
    #
    # Chỉ xét T-2 hoặc T-3.
    #
    # Ví dụ:
    #
    # Hôm nay = T
    # T-1
    # T-2  ← có thể là đáy mới
    # T-3  ← có thể là đáy mới
    #
    # ========================================================

    candidates = []

    for offset in RECENT_OFFSETS:

        recent_index = (
            latest_index - offset
        )

        if recent_index <= 0:
            continue

        if recent_index >= len(df):
            continue

        candidates.append(
            recent_index
        )

    if not candidates:
        return None

    # ========================================================
    # TÌM ĐÁY CŨ
    # ========================================================

    cutoff_date = (
        latest_date
        - pd.Timedelta(
            days=LOOKBACK_DAYS
        )
    )

    old_df = df[
        (df["time"] >= cutoff_date)
        &
        (df.index < min(candidates))
    ].copy()

    if len(old_df) < 30:
        return None

    old_pivots = find_price_pivots(
        old_df
    )

    if not old_pivots:
        return None

    # MACD pivots toàn bộ
    macd_pivots = find_macd_pivots(
        df
    )

    if not macd_pivots:
        return None

    # ========================================================
    # THỬ T-2 VÀ T-3
    # ========================================================

    for recent_index in candidates:

        # ----------------------------------------------------
        # MACD phải tăng ít nhất 1 nến sau đáy mới
        # ----------------------------------------------------

        if (
            recent_index
            + MACD_RISE_BARS
            >= len(df)
        ):
            continue

        macd_at_new = df.loc[
            recent_index,
            "macd"
        ]

        macd_after_new = df.loc[
            recent_index
            + MACD_RISE_BARS,
            "macd"
        ]

        if not (
            macd_after_new
            > macd_at_new
        ):
            continue

        # ----------------------------------------------------
        # Tìm đáy cũ gần nhất nhưng đủ khoảng cách
        # ----------------------------------------------------

        valid_old_pivots = []

        for pivot in old_pivots:

            old_date = old_df.iloc[
                pivot
            ]["time"]

            matches = df.index[
                df["time"] == old_date
            ].tolist()

            if not matches:
                continue

            old_index = matches[-1]

            if (
                recent_index
                - old_index
                >= MIN_DISTANCE
            ):

                valid_old_pivots.append(
                    old_index
                )

        if not valid_old_pivots:
            continue

        # Đáy cũ gần đáy mới nhất
        old_index = (
            valid_old_pivots[-1]
        )

        # ----------------------------------------------------
        # MACD tại đáy cũ
        # ----------------------------------------------------

        old_macd_candidates = [
            x
            for x in macd_pivots
            if (
                abs(x - old_index)
                <= 5
                and
                x < recent_index
            )
        ]

        if not old_macd_candidates:
            continue

        old_macd_index = min(
            old_macd_candidates,
            key=lambda x:
            abs(x - old_index)
        )

        # ----------------------------------------------------
        # GIÁ
        # ----------------------------------------------------

        old_price = float(
            df.loc[
                old_index,
                "low"
            ]
        )

        new_price = float(
            df.loc[
                recent_index,
                "low"
            ]
        )

        # ----------------------------------------------------
        # MACD
        # ----------------------------------------------------

        old_macd = float(
            df.loc[
                old_macd_index,
                "macd"
            ]
        )

        new_macd = float(
            df.loc[
                recent_index,
                "macd"
            ]
        )

        # ----------------------------------------------------
        # PHÂN KỲ DƯƠNG
        # ----------------------------------------------------

        price_lower_low = (
            new_price
            < old_price
        )

        macd_higher_low = (
            new_macd
            > old_macd
        )

        if not (
            price_lower_low
            and macd_higher_low
        ):
            continue

        return {
            "Mã": symbol,
            "Khung": TIMEFRAME,
            "Đáy cũ": df.loc[
                old_index,
                "time"
            ],
            "Đáy mới": df.loc[
                recent_index,
                "time"
            ],
            "Giá đáy cũ": old_price,
            "Giá đáy mới": new_price,
            "MACD đáy cũ": old_macd,
            "MACD đáy mới": new_macd,
            "Giá thay đổi": (
                new_price / old_price
            ) - 1,
            "MACD thay đổi": (
                new_macd - old_macd
            ),
            "Đáy mới cách hiện tại": offset
            if False else (
                latest_index
                - recent_index
            )
        }

    return None


# ============================================================
# MAIN
# ============================================================

print()
print("=" * 80)
print("TRANG 2 - PHÂN KỲ DƯƠNG MACD")
print("=" * 80)

print()
print(f"Khung thời gian : {TIMEFRAME}")
print("MACD            : EMA 12 - EMA 26")
print("Signal          : 9")
print("Đáy mới         : T-2 hoặc T-3")
print("MACD sau đáy    : Tăng ít nhất 1 nến")
print("Khoảng cách     : >= 5 nến")
print("Lookback        : 180 ngày")
print()
print("Đây là bộ lọc ĐỘC LẬP.")
print("Không lấy kết quả từ Trang 1 hoặc Trang 3.")
print("=" * 80)


# ============================================================
# LOAD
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
    f"TỔNG SỐ MÃ: {len(symbols)}"
)

print("=" * 80)


# ============================================================
# 1D: LOAD DATABASE MỘT LẦN
# ============================================================

daily_df = None

if TIMEFRAME == "1D":

    try:

        daily_df = load_daily_data()

    except Exception as e:

        print(
            f"❌ Lỗi database: {e}"
        )

        raise SystemExit


# ============================================================
# CHẠY
# ============================================================

passed = []

for index, symbol in enumerate(
    symbols,
    start=1
):

    print(
        f"[{index}/{len(symbols)}] "
        f"{symbol}"
    )

    if TIMEFRAME == "1D":

        symbol_df = daily_df[
            daily_df["symbol"]
            == symbol
        ].copy()

    elif TIMEFRAME == "1H":

        symbol_df = load_hourly_data(
            symbol
        )

    else:

        raise ValueError(
            "TIMEFRAME chỉ được là "
            "'1D' hoặc '1H'."
        )

    if symbol_df.empty:

        print(
            "  → Không có dữ liệu"
        )

        continue

    result = analyze_symbol(
        symbol,
        symbol_df
    )

    if result is None:

        print(
            "  → Không có phân kỳ"
        )

        continue

    passed.append(result)

    print(
        "  ✅ PHÂN KỲ DƯƠNG"
    )

    print(
        f"  Đáy cũ : "
        f"{result['Đáy cũ']}"
    )

    print(
        f"  Đáy mới: "
        f"{result['Đáy mới']}"
    )

    print(
        f"  Giá    : "
        f"{result['Giá đáy cũ']:.2f}"
        f" → "
        f"{result['Giá đáy mới']:.2f}"
    )

    print(
        f"  MACD   : "
        f"{result['MACD đáy cũ']:.4f}"
        f" → "
        f"{result['MACD đáy mới']:.4f}"
    )


# ============================================================
# KẾT QUẢ
# ============================================================

result_df = pd.DataFrame(
    passed
)

print()
print("=" * 80)
print("CÁC MÃ CÓ PHÂN KỲ DƯƠNG")
print("=" * 80)

if result_df.empty:

    print(
        "Không có mã nào đạt."
    )

else:

    print(
        result_df.to_string(
            index=False
        )
    )


# ============================================================
# LƯU
# ============================================================

OUTPUT_FILE = (
    f"ket_qua_phan_ky_macd_{TIMEFRAME}.xlsx"
)

result_df.to_excel(
    OUTPUT_FILE,
    index=False
)

print()
print(
    f"Tổng số mã kiểm tra: "
    f"{len(symbols)}"
)

print(
    f"Số mã có phân kỳ  : "
    f"{len(result_df)}"
)

print(
    f"Đã lưu file        : "
    f"{OUTPUT_FILE}"
)

print()
print("=" * 80)
print("HOÀN TẤT TRANG 2")
print("=" * 80)