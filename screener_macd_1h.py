from vnstock.api.quote import Quote

import pandas as pd
import sqlite3
import time

from pathlib import Path
from datetime import datetime, timedelta


# ============================================================
# CẤU HÌNH
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

UNIVERSE_FILE = BASE_DIR / "universe.txt"

DB_FILE = BASE_DIR / "stock_1h.db"
OUTPUT_FILE = BASE_DIR / "ket_qua_phan_ky_macd_1H.xlsx"


# ============================================================
# MACD
# ============================================================

MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9


# ============================================================
# PHÂN KỲ
# ============================================================

LOOKBACK_BARS = 60
PIVOT_N = 3


# ============================================================
# CACHE 1H
# ============================================================

# Lần đầu chưa có cache:
INITIAL_HISTORY_DAYS = 365

# Khi đã có cache:
UPDATE_LOOKBACK_DAYS = 7


# ============================================================
# API FREE
# ============================================================

# Gói hiện tại của bạn:
# 60 requests/phút
#
# Chủ động giới hạn ở 40 request/phút
# để tránh đụng trần.

MAX_REQUESTS_PER_MINUTE = 40

REQUEST_WINDOW_SECONDS = 60

RATE_LIMIT_WAIT = 65

RETRY_WAIT = 5

MAX_RETRY = 5


# ============================================================
# REQUEST CONTROLLER
# ============================================================

request_times = []


def wait_for_request_slot():

    global request_times

    while True:

        now = time.time()

        request_times = [
            t
            for t in request_times
            if now - t < REQUEST_WINDOW_SECONDS
        ]

        if len(request_times) < MAX_REQUESTS_PER_MINUTE:

            request_times.append(now)

            return

        oldest = min(request_times)

        wait_seconds = (
            REQUEST_WINDOW_SECONDS
            - (now - oldest)
            + 1
        )

        print()
        print(
            f"⏳ Request nội bộ: "
            f"{len(request_times)}/"
            f"{MAX_REQUESTS_PER_MINUTE}"
        )

        print(
            f"   Chờ {wait_seconds:.0f} giây..."
        )

        time.sleep(
            max(wait_seconds, 1)
        )


# ============================================================
# NHẬN DIỆN RATE LIMIT
# ============================================================

def is_rate_limit_error(error):

    text = str(error).lower()

    keywords = [
        "rate limit",
        "maximum api request",
        "requests/min",
        "too many requests",
        "429",
        "limit exceeded",
    ]

    return any(
        keyword in text
        for keyword in keywords
    )


# ============================================================
# NHẬN DIỆN TIMEOUT / CONNECTION
# ============================================================

def is_connection_error(error):

    text = str(error).lower()

    keywords = [
        "timed out",
        "timeout",
        "connection",
        "connectionpool",
        "read timed out",
        "connection reset",
        "connecterror",
    ]

    return any(
        keyword in text
        for keyword in keywords
    )


# ============================================================
# ĐỌC UNIVERSE
# ============================================================

def load_universe():

    if not UNIVERSE_FILE.exists():

        print()
        print(
            "❌ Không tìm thấy universe.txt"
        )

        print(
            f"   File: {UNIVERSE_FILE}"
        )

        return []

    with open(
        UNIVERSE_FILE,
        "r",
        encoding="utf-8-sig"
    ) as f:

        symbols = []

        for line in f:

            symbol = line.strip().upper()

            if not symbol:
                continue

            if not symbol.isalnum():
                continue

            if not (
                3 <= len(symbol) <= 4
            ):
                continue

            symbols.append(symbol)

    # Loại mã trùng
    symbols = list(
        dict.fromkeys(symbols)
    )

    return symbols


# ============================================================
# DATABASE
# ============================================================

def create_database():

    conn = sqlite3.connect(
        DB_FILE
    )

    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS hourly_prices (
            symbol TEXT,
            time TEXT,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume REAL,
            PRIMARY KEY (symbol, time)
        )
    """)

    conn.commit()

    conn.close()


# ============================================================
# ĐỌC CACHE
# ============================================================

def load_cached_data(symbol):

    conn = sqlite3.connect(
        DB_FILE
    )

    query = """
        SELECT
            time,
            open,
            high,
            low,
            close,
            volume
        FROM hourly_prices
        WHERE symbol = ?
        ORDER BY time
    """

    df = pd.read_sql_query(
        query,
        conn,
        params=(symbol,)
    )

    conn.close()

    if df.empty:

        return df

    df["time"] = pd.to_datetime(
        df["time"],
        errors="coerce"
    )

    for column in [
        "open",
        "high",
        "low",
        "close",
        "volume",
    ]:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    df = df.dropna(
        subset=[
            "time",
            "open",
            "high",
            "low",
            "close",
            "volume",
        ]
    )

    df = df.sort_values(
        "time"
    )

    df = df.drop_duplicates(
        subset=["time"],
        keep="last"
    )

    return df


# ============================================================
# LƯU CACHE
# ============================================================

def save_data(symbol, df):

    if df is None or df.empty:

        return

    conn = sqlite3.connect(
        DB_FILE
    )

    rows = []

    for _, row in df.iterrows():

        try:

            rows.append(
                (
                    symbol,
                    str(row["time"]),
                    float(row["open"]),
                    float(row["high"]),
                    float(row["low"]),
                    float(row["close"]),
                    float(row["volume"]),
                )
            )

        except Exception:

            continue

    if rows:

        conn.executemany(
            """
            INSERT OR REPLACE INTO hourly_prices
            (
                symbol,
                time,
                open,
                high,
                low,
                close,
                volume
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows
        )

    conn.commit()

    conn.close()


# ============================================================
# CHUẨN HÓA DATA
# ============================================================

def normalize_dataframe(df):

    if df is None or df.empty:

        return None

    required = [
        "time",
        "open",
        "high",
        "low",
        "close",
        "volume",
    ]

    for column in required:

        if column not in df.columns:

            print(
                f"⚠️ Thiếu cột: {column}"
            )

            return None

    df = df.copy()

    df["time"] = pd.to_datetime(
        df["time"],
        errors="coerce"
    )

    for column in [
        "open",
        "high",
        "low",
        "close",
        "volume",
    ]:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    df = df.dropna(
        subset=required
    )

    if df.empty:

        return None

    df = df.sort_values(
        "time"
    )

    df = df.drop_duplicates(
        subset=["time"],
        keep="last"
    )

    return df


# ============================================================
# GỌI API
# ============================================================

def call_api(
    symbol,
    start_date,
    end_date
):

    for attempt in range(
        1,
        MAX_RETRY + 1
    ):

        try:

            wait_for_request_slot()

            quote = Quote(
                symbol=symbol,
                source="VCI"
            )

            df = quote.history(
                start=start_date,
                end=end_date,
                interval="1H"
            )

            return normalize_dataframe(
                df
            )

        except Exception as e:

            # ------------------------------------------------
            # RATE LIMIT
            # ------------------------------------------------

            if is_rate_limit_error(e):

                print()
                print(
                    f"⚠️ RATE LIMIT: {symbol}"
                )

                print(
                    f"   Chờ "
                    f"{RATE_LIMIT_WAIT} giây..."
                )

                time.sleep(
                    RATE_LIMIT_WAIT
                )

                request_times.clear()

                continue

            # ------------------------------------------------
            # TIMEOUT / CONNECTION
            # ------------------------------------------------

            if is_connection_error(e):

                print()
                print(
                    f"⚠️ TIMEOUT/CONNECTION: "
                    f"{symbol}"
                )

                if attempt < MAX_RETRY:

                    time.sleep(
                        RETRY_WAIT
                    )

                    continue

            # ------------------------------------------------
            # LỖI KHÁC
            # ------------------------------------------------

            print()
            print(
                f"❌ API {symbol}: {e}"
            )

            return None

    return None


# ============================================================
# CẬP NHẬT CACHE - CHỈ DÙNG TRONG PHIÊN
# ============================================================

def update_symbol(symbol):

    cached = load_cached_data(
        symbol
    )

    # --------------------------------------------------------
    # CHƯA CÓ CACHE
    # --------------------------------------------------------

    if cached.empty:

        today = datetime.now()

        start_date = (
            today
            - timedelta(
                days=INITIAL_HISTORY_DAYS
            )
        ).strftime("%Y-%m-%d")

        end_date = today.strftime(
            "%Y-%m-%d"
        )

        print(
            f"  📥 {symbol}: "
            f"Tải lịch sử 1H lần đầu"
        )

    # --------------------------------------------------------
    # ĐÃ CÓ CACHE
    # --------------------------------------------------------

    else:

        today = datetime.now()

        start_date = (
            today
            - timedelta(
                days=UPDATE_LOOKBACK_DAYS
            )
        ).strftime("%Y-%m-%d")

        end_date = today.strftime(
            "%Y-%m-%d"
        )

        print(
            f"  🔄 {symbol}: "
            f"Cập nhật 1H"
        )

    df = call_api(
        symbol,
        start_date,
        end_date
    )

    if df is not None and not df.empty:

        save_data(
            symbol,
            df
        )

    return load_cached_data(
        symbol
    )


# ============================================================
# LOẠI NẾN 1H CHƯA ĐÓNG
# ============================================================

def remove_incomplete_candle(df):

    if df.empty:

        return df

    df = df.copy()

    df["time"] = pd.to_datetime(
        df["time"]
    )

    now = datetime.now()

    current_date = now.date()

    current_minutes = (
        now.hour * 60
        + now.minute
    )

    keep = []

    for _, row in df.iterrows():

        candle_time = row["time"]

        candle_date = (
            candle_time.date()
        )

        # ----------------------------------------------------
        # Ngày trước
        # ----------------------------------------------------

        if candle_date < current_date:

            keep.append(True)

            continue

        # ----------------------------------------------------
        # Ngày tương lai
        # ----------------------------------------------------

        if candle_date > current_date:

            keep.append(False)

            continue

        candle_start = (
            candle_time.hour * 60
            + candle_time.minute
        )

        # 09:00 - 10:00
        if candle_start == 9 * 60:

            keep.append(
                current_minutes >= 10 * 60
            )

            continue

        # 10:00 - 11:00
        if candle_start == 10 * 60:

            keep.append(
                current_minutes >= 11 * 60
            )

            continue

        # 11:00 - 11:30
        if candle_start == 11 * 60:

            keep.append(
                current_minutes >= 11 * 60 + 30
            )

            continue

        # 13:00 - 14:00
        if candle_start == 13 * 60:

            keep.append(
                current_minutes >= 14 * 60
            )

            continue

        # 14:00 - 14:45
        if candle_start == 14 * 60:

            keep.append(
                current_minutes >= 14 * 60 + 45
            )

            continue

        keep.append(True)

    return df[
        keep
    ].copy()


# ============================================================
# TÍNH MACD
# ============================================================

def calculate_macd(df):

    df = df.copy()

    ema_fast = (
        df["close"]
        .ewm(
            span=MACD_FAST,
            adjust=False
        )
        .mean()
    )

    ema_slow = (
        df["close"]
        .ewm(
            span=MACD_SLOW,
            adjust=False
        )
        .mean()
    )

    df["macd"] = (
        ema_fast
        - ema_slow
    )

    df["signal"] = (
        df["macd"]
        .ewm(
            span=MACD_SIGNAL,
            adjust=False
        )
        .mean()
    )

    df["histogram"] = (
        df["macd"]
        - df["signal"]
    )

    return df


# ============================================================
# TÌM PIVOT LOW
# ============================================================

def find_pivot_lows(
    series,
    pivot_n
):

    values = series.values

    pivots = []

    for i in range(
        pivot_n,
        len(values) - pivot_n
    ):

        current = values[i]

        left = values[
            i - pivot_n:i
        ]

        right = values[
            i + 1:
            i + pivot_n + 1
        ]

        if (
            current < left.min()
            and
            current <= right.min()
        ):

            pivots.append(i)

    return pivots


# ============================================================
# PHÂN KỲ DƯƠNG
# ============================================================

def detect_bullish_divergence(df):

    if df.empty:

        return None

    minimum_bars = (
        MACD_SLOW
        + MACD_SIGNAL
        + PIVOT_N * 2
        + 10
    )

    if len(df) < minimum_bars:

        return None

    df = df.tail(
        LOOKBACK_BARS
    ).copy()

    df = df.reset_index(
        drop=True
    )

    price_pivots = find_pivot_lows(
        df["low"],
        PIVOT_N
    )

    if len(price_pivots) < 2:

        return None

    p1 = price_pivots[-2]

    p2 = price_pivots[-1]

    if p2 <= p1:

        return None

    # --------------------------------------------------------
    # GIÁ
    # --------------------------------------------------------

    price_1 = float(
        df.loc[p1, "low"]
    )

    price_2 = float(
        df.loc[p2, "low"]
    )

    # Đáy sau thấp hơn
    if not (
        price_2 < price_1
    ):

        return None

    # --------------------------------------------------------
    # MACD
    # --------------------------------------------------------

    macd_1 = float(
        df.loc[p1, "macd"]
    )

    macd_2 = float(
        df.loc[p2, "macd"]
    )

    # MACD đáy sau cao hơn
    if not (
        macd_2 > macd_1
    ):

        return None

    return {
        "pivot_1_time":
            df.loc[p1, "time"],

        "pivot_2_time":
            df.loc[p2, "time"],

        "price_1":
            price_1,

        "price_2":
            price_2,

        "macd_1":
            macd_1,

        "macd_2":
            macd_2,

        "current_price":
            float(
                df.iloc[-1]["close"]
            ),

        "current_macd":
            float(
                df.iloc[-1]["macd"]
            ),

        "current_signal":
            float(
                df.iloc[-1]["signal"]
            ),

        "current_histogram":
            float(
                df.iloc[-1]["histogram"]
            ),

        "bars_since_pivot":
            len(df) - 1 - p2,
    }


# ============================================================
# PHÂN TÍCH TỪ CACHE
# ============================================================

def analyze_cached_symbol(symbol):

    """
    Dùng cho cuối tuần / ngày nghỉ.

    TUYỆT ĐỐI KHÔNG GỌI API.

    Chỉ:
        stock_1h.db
            ↓
        MACD
            ↓
        phân kỳ
    """

    df = load_cached_data(
        symbol
    )

    if df.empty:

        return None

    # --------------------------------------------------------
    # Không loại nến theo thời gian hiện tại ở cuối tuần.
    #
    # Vì dữ liệu mới nhất trong DB là nến đã đóng của
    # phiên gần nhất.
    # --------------------------------------------------------

    df = calculate_macd(
        df
    )

    signal = (
        detect_bullish_divergence(
            df
        )
    )

    if signal is None:

        return None

    return {
        "symbol": symbol,
        **signal,
    }


# ============================================================
# PHÂN TÍCH TRONG PHIÊN
# ============================================================

def analyze_live_symbol(symbol):

    """
    Dùng trong phiên.

    Quy trình:

        API
         ↓
        cache
         ↓
        chỉ dùng nến đã đóng
         ↓
        MACD
         ↓
        phân kỳ
    """

    df = update_symbol(
        symbol
    )

    if df.empty:

        return None

    # Chỉ dùng nến đã đóng
    df = remove_incomplete_candle(
        df
    )

    if df.empty:

        return None

    df = calculate_macd(
        df
    )

    signal = (
        detect_bullish_divergence(
            df
        )
    )

    if signal is None:

        return None

    return {
        "symbol": symbol,
        **signal,
    }


# ============================================================
# TRẠNG THÁI THỊ TRƯỜNG
# ============================================================

def get_session_state():

    now = datetime.now()

    weekday = now.weekday()

    minutes = (
        now.hour * 60
        + now.minute
    )

    # --------------------------------------------------------
    # THỨ 7 / CHỦ NHẬT
    # --------------------------------------------------------

    if weekday >= 5:

        return "WEEKEND"

    # --------------------------------------------------------
    # TRƯỚC 09:00
    # --------------------------------------------------------

    if minutes < 9 * 60:

        return "BEFORE"

    # --------------------------------------------------------
    # PHIÊN SÁNG
    # --------------------------------------------------------

    if (
        9 * 60
        <= minutes
        < 11 * 60 + 30
    ):

        return "MORNING"

    # --------------------------------------------------------
    # NGHỈ TRƯA
    # --------------------------------------------------------

    if (
        11 * 60 + 30
        <= minutes
        < 13 * 60
    ):

        return "LUNCH"

    # --------------------------------------------------------
    # PHIÊN CHIỀU
    # --------------------------------------------------------

    if (
        13 * 60
        <= minutes
        <= 14 * 60 + 45
    ):

        return "AFTERNOON"

    # --------------------------------------------------------
    # SAU PHIÊN
    # --------------------------------------------------------

    return "AFTER"


# ============================================================
# CHỜ
# ============================================================

def wait_seconds(seconds):

    while seconds > 0:

        sleep_time = min(
            seconds,
            60
        )

        time.sleep(
            sleep_time
        )

        seconds -= sleep_time


# ============================================================
# LƯU KẾT QUẢ CHO WEB
# ============================================================

def save_results(results):
    """Lưu chỉ các mã có phân kỳ dương để app.py đọc."""
    columns = [
        "symbol", "pivot_1_time", "pivot_2_time",
        "price_1", "price_2", "macd_1", "macd_2",
        "current_price", "current_macd", "current_signal",
        "current_histogram", "bars_since_pivot"
    ]
    df = pd.DataFrame(results)
    if df.empty:
        df = pd.DataFrame(columns=columns)
    else:
        for col in columns:
            if col not in df.columns:
                df[col] = None
        df = df[columns]
    df.to_excel(OUTPUT_FILE, index=False, engine="openpyxl")
    return df


# ============================================================
# QUÉT TỪ CACHE
# ============================================================

def run_cache_scan(symbols):

    print()
    print("=" * 80)
    print(
        "📦 CHẾ ĐỘ CACHE - KHÔNG GỌI API"
    )
    print("=" * 80)

    print()
    print(
        "Ngày nghỉ / cuối tuần."
    )

    print(
        "Sử dụng dữ liệu 1H gần nhất "
        "đã lưu trong stock_1h.db."
    )

    print(
        "Không tải dữ liệu mới."
    )

    print()

    results = []

    total = len(symbols)

    for index, symbol in enumerate(
        symbols,
        start=1
    ):

        print(
            f"[{index}/{total}] "
            f"ĐANG KIỂM TRA: {symbol}"
        )

        result = analyze_cached_symbol(
            symbol
        )

        if result is not None:

            results.append(
                result
            )

            print(
                "  ✅ PHÂN KỲ DƯƠNG"
            )

            print(
                f"     Giá: "
                f"{result['current_price']:,.2f}"
            )

            print(
                f"     Đáy giá: "
                f"{result['price_1']:,.2f}"
                f" → "
                f"{result['price_2']:,.2f}"
            )

            print(
                f"     MACD: "
                f"{result['macd_1']:.4f}"
                f" → "
                f"{result['macd_2']:.4f}"
            )

        else:

            print(
                "  → Không có tín hiệu"
            )

    print()
    print("=" * 80)
    print("KẾT QUẢ LỌC CACHE")
    print("=" * 80)

    print()

    print(
        f"Tổng mã: "
        f"{len(symbols):,}"
    )

    print(
        f"Phân kỳ dương: "
        f"{len(results):,}"
    )

    print()

    if results:

        print(
            "📌 CÁC MÃ CÓ PHÂN KỲ DƯƠNG:"
        )

        print(
            "-" * 80
        )

        for item in results:

            print(
                f"{item['symbol']:>6} | "
                f"Giá: "
                f"{item['current_price']:>10,.2f} | "
                f"MACD: "
                f"{item['macd_1']:>8.4f}"
                f" → "
                f"{item['macd_2']:>8.4f}"
            )

    else:

        print(
            "Không có mã nào "
            "có phân kỳ dương."
        )

    save_results(results)

    print(f"💾 Đã lưu kết quả web: {OUTPUT_FILE.name}")
    print()

    return results


# ============================================================
# QUÉT LIVE
# ============================================================

def run_live_scan(
    symbols,
    scan_number
):

    print()
    print("=" * 80)

    print(
        f"🔎 VÒNG QUÉT LIVE 1H #{scan_number}"
    )

    print("=" * 80)

    print()

    print(
        f"Thời gian: "
        f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    )

    print(
        f"Số mã: "
        f"{len(symbols):,}"
    )

    print()

    results = []

    total = len(symbols)

    for index, symbol in enumerate(
        symbols,
        start=1
    ):

        print(
            f"[{index}/{total}] "
            f"ĐANG KIỂM TRA: {symbol}"
        )

        result = analyze_live_symbol(
            symbol
        )

        if result is not None:

            results.append(
                result
            )

            print(
                "  ✅ PHÂN KỲ DƯƠNG"
            )

            print(
                f"     Giá: "
                f"{result['current_price']:,.2f}"
            )

            print(
                f"     Đáy giá: "
                f"{result['price_1']:,.2f}"
                f" → "
                f"{result['price_2']:,.2f}"
            )

            print(
                f"     MACD: "
                f"{result['macd_1']:.4f}"
                f" → "
                f"{result['macd_2']:.4f}"
            )

        else:

            print(
                "  → Không có tín hiệu"
            )

    print()
    print("=" * 80)
    print(
        f"KẾT QUẢ VÒNG QUÉT #{scan_number}"
    )
    print("=" * 80)

    print()

    print(
        f"Tổng mã: "
        f"{len(symbols):,}"
    )

    print(
        f"Phân kỳ dương: "
        f"{len(results):,}"
    )

    print()

    if results:

        print(
            "📌 CÁC MÃ CÓ PHÂN KỲ DƯƠNG:"
        )

        print(
            "-" * 80
        )

        for item in results:

            print(
                f"{item['symbol']:>6} | "
                f"Giá: "
                f"{item['current_price']:>10,.2f} | "
                f"MACD: "
                f"{item['macd_1']:>8.4f}"
                f" → "
                f"{item['macd_2']:>8.4f}"
            )

    else:

        print(
            "Không có mã nào "
            "có phân kỳ dương."
        )

    save_results(results)

    print(f"💾 Đã lưu kết quả web: {OUTPUT_FILE.name}")
    print()

    return results


# ============================================================
# TÍNH THỜI GIAN ĐẾN VÒNG QUÉT TIẾP
# ============================================================

def seconds_until_next_scan():

    now = datetime.now()

    state = get_session_state()

    # --------------------------------------------------------
    # PHIÊN SÁNG
    # --------------------------------------------------------

    if state == "MORNING":

        candidates = []

        for hour in [10, 11]:

            target = now.replace(
                hour=hour,
                minute=0,
                second=0,
                microsecond=0
            )

            if target > now:

                candidates.append(
                    target
                )

        if candidates:

            target = min(
                candidates
            )

            return max(
                int(
                    (
                        target - now
                    ).total_seconds()
                ),
                1
            )

        # Hết các mốc sáng
        target = now.replace(
            hour=13,
            minute=0,
            second=0,
            microsecond=0
        )

        return max(
            int(
                (
                    target - now
                ).total_seconds()
            ),
            1
        )

    # --------------------------------------------------------
    # NGHỈ TRƯA
    # --------------------------------------------------------

    if state == "LUNCH":

        target = now.replace(
            hour=13,
            minute=0,
            second=0,
            microsecond=0
        )

        return max(
            int(
                (
                    target - now
                ).total_seconds()
            ),
            1
        )

    # --------------------------------------------------------
    # PHIÊN CHIỀU
    # --------------------------------------------------------

    if state == "AFTERNOON":

        target = now.replace(
            hour=14,
            minute=0,
            second=0,
            microsecond=0
        )

        if target > now:

            return max(
                int(
                    (
                        target - now
                    ).total_seconds()
                ),
                1
            )

        target = now.replace(
            hour=14,
            minute=45,
            second=0,
            microsecond=0
        )

        return max(
            int(
                (
                    target - now
                ).total_seconds()
            ),
            1
        )

    return 60


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 80)
    print(
        "SCREENER PHÂN KỲ DƯƠNG MACD - KHUNG 1H"
    )
    print("=" * 80)

    print()

    print(
        "Universe: universe.txt"
    )

    print(
        "Database: stock_1h.db"
    )

    print()

    print(
        f"MACD: "
        f"{MACD_FAST}-"
        f"{MACD_SLOW}-"
        f"{MACD_SIGNAL}"
    )

    print(
        f"Lookback: "
        f"{LOOKBACK_BARS} nến"
    )

    print(
        f"Pivot: "
        f"{PIVOT_N}"
    )

    print()

    print(
        "Điều kiện phân kỳ:"
    )

    print(
        "1. Giá tạo đáy sau thấp hơn đáy trước"
    )

    print(
        "2. MACD tạo đáy sau cao hơn đáy trước"
    )

    print(
        "3. Trong phiên: chỉ dùng nến 1H đã đóng"
    )

    print()

    # ========================================================
    # UNIVERSE
    # ========================================================

    symbols = load_universe()

    if not symbols:

        return

    print(
        f"✅ Universe: "
        f"{len(symbols):,} mã"
    )

    # ========================================================
    # DATABASE
    # ========================================================

    create_database()

    print(
        f"✅ Database: "
        f"{DB_FILE.name}"
    )

    # ========================================================
    # KIỂM TRA TRẠNG THÁI
    # ========================================================

    state = get_session_state()

    # ========================================================
    # CUỐI TUẦN
    # ========================================================

    if state == "WEEKEND":

        run_cache_scan(
            symbols
        )

        print()
        print("=" * 80)
        print(
            "🏁 HOÀN TẤT LỌC CUỐI TUẦN"
        )
        print("=" * 80)

        print(
            "Không có API request."
        )

        return

    # ========================================================
    # TRƯỚC PHIÊN
    # ========================================================

    if state == "BEFORE":

        now = datetime.now()

        target = now.replace(
            hour=9,
            minute=0,
            second=0,
            microsecond=0
        )

        seconds = max(
            int(
                (
                    target - now
                ).total_seconds()
            ),
            0
        )

        print()
        print(
            "⏰ Chưa đến phiên giao dịch."
        )

        print(
            "Chương trình sẽ chờ đến 09:00."
        )

        print(
            "Nhấn Ctrl+C để dừng."
        )

        wait_seconds(
            seconds
        )

    # ========================================================
    # NGHỈ TRƯA
    # ========================================================

    elif state == "LUNCH":

        now = datetime.now()

        target = now.replace(
            hour=13,
            minute=0,
            second=0,
            microsecond=0
        )

        seconds = max(
            int(
                (
                    target - now
                ).total_seconds()
            ),
            0
        )

        print()
        print(
            "☕ HIỆN TẠI ĐANG NGHỈ TRƯA"
        )

        print(
            "Không gọi API."
        )

        print(
            "Sẽ tiếp tục lúc 13:00."
        )

        wait_seconds(
            seconds
        )

    # ========================================================
    # SAU PHIÊN
    # ========================================================

    elif state == "AFTER":

        # Sau phiên:
        # vẫn cho phép lọc cache một lần.

        print()
        print(
            "🏁 ĐÃ HẾT PHIÊN GIAO DỊCH"
        )

        print()
        print(
            "Chuyển sang chế độ CACHE."
        )

        run_cache_scan(
            symbols
        )

        print()
        print(
            "Không gọi API."
        )

        return

    # ========================================================
    # LIVE LOOP
    # ========================================================

    scan_number = 1

    while True:

        state = get_session_state()

        # ----------------------------------------------------
        # Nếu rơi vào cuối tuần
        # ----------------------------------------------------

        if state == "WEEKEND":

            print()
            print(
                "📅 Cuối tuần."
            )

            break

        # ----------------------------------------------------
        # Nghỉ trưa
        # ----------------------------------------------------

        if state == "LUNCH":

            now = datetime.now()

            target = now.replace(
                hour=13,
                minute=0,
                second=0,
                microsecond=0
            )

            seconds = max(
                int(
                    (
                        target - now
                    ).total_seconds()
                ),
                1
            )

            print()
            print("=" * 80)

            print(
                "☕ NGHỈ TRƯA"
            )

            print(
                "Không gọi API."
            )

            print(
                "Tiếp tục lúc 13:00."
            )

            print("=" * 80)

            wait_seconds(
                seconds
            )

            continue

        # ----------------------------------------------------
        # Sau phiên
        # ----------------------------------------------------

        if state == "AFTER":

            print()
            print("=" * 80)

            print(
                "🏁 KẾT THÚC PHIÊN HÔM NAY"
            )

            print("=" * 80)

            print()

            print(
                "Chạy một lần lọc CACHE cuối ngày..."
            )

            run_cache_scan(
                symbols
            )

            print()
            print(
                "Screener tự dừng."
            )

            break

        # ----------------------------------------------------
        # PHIÊN GIAO DỊCH
        # ----------------------------------------------------

        run_live_scan(
            symbols,
            scan_number
        )

        scan_number += 1

        # ----------------------------------------------------
        # TÍNH LẦN QUÉT TIẾP
        # ----------------------------------------------------

        seconds = (
            seconds_until_next_scan()
        )

        next_time = (
            datetime.now()
            + timedelta(
                seconds=seconds
            )
        )

        print()
        print("=" * 80)

        print(
            "⏳ ĐÃ XONG VÒNG QUÉT"
        )

        print(
            f"Vòng tiếp theo: "
            f"{next_time:%H:%M:%S}"
        )

        print(
            "Trong thời gian chờ: KHÔNG gọi API."
        )

        print(
            "Nhấn Ctrl+C để dừng."
        )

        print("=" * 80)

        wait_seconds(
            seconds
        )


# ============================================================
# CHẠY
# ============================================================

if __name__ == "__main__":

    try:

        main()

    except KeyboardInterrupt:

        print()
        print()
        print("=" * 80)

        print(
            "🛑 ĐÃ DỪNG SCREENER"
        )

        print(
            "Người dùng nhấn Ctrl+C."
        )

        print("=" * 80)