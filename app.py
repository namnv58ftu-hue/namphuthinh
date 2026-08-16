import streamlit as st
import pandas as pd
import subprocess
import sys
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent
LOGO_FILE = BASE_DIR / "logo.png"

SCRIPTS = {
    "macd_1h": BASE_DIR / "screener_macd_1h.py",
    "macd_1d": BASE_DIR / "screener_macd_1d.py",
    "volume": BASE_DIR / "screener_volume_db.py",
    "dividend": BASE_DIR / "screener_dividend.py",
}

OUTPUTS = {
    "macd_1h": BASE_DIR / "ket_qua_phan_ky_macd_1H.xlsx",
    "macd_1d": BASE_DIR / "ket_qua_phan_ky_macd_1D.xlsx",
    "volume": BASE_DIR / "ket_qua_trang_1_thanh_khoan.xlsx",
    "dividend": BASE_DIR / "ket_qua_loc_co_tuc.xlsx",
}

st.set_page_config(
    page_title="Nam Phù Thịnh | Stock Analysis",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
:root {
 --navy:#14213d; --navy2:#20375f; --cyan:#0785c1;
 --cyan-soft:#eaf7fc; --orange:#f59e0b; --bg:#f4f7fa;
 --text:#17233c; --muted:#687386; --line:#dfe5ec;
}
.stApp {background:var(--bg); color:var(--text);}
.block-container {max-width:1380px; padding:18px 30px 45px;}
div[data-testid="stVerticalBlock"] > div {gap:.35rem;}
.element-container {margin-bottom:.15rem;}

.brand-header {
 display:flex; align-items:center; gap:18px; background:#fff;
 border:1px solid var(--line); border-radius:16px;
 padding:13px 20px; margin-bottom:10px;
 box-shadow:0 4px 16px rgba(20,33,61,.05);
}
.brand-logo {width:70px; height:70px; object-fit:contain; border-radius:11px;}
.brand-name {font-size:29px; font-weight:850; letter-spacing:-.5px; color:var(--navy);}
.brand-tagline {margin-top:5px; color:var(--muted); font-size:13px;}

.nav-sticky {
 position:sticky; top:0; z-index:999; padding:5px 0 12px;
 background:rgba(244,247,250,.96); backdrop-filter:blur(12px);
}
.navbar {
 display:grid; grid-template-columns:repeat(5,1fr); gap:7px;
 background:#fff; border:1px solid var(--line); border-radius:13px;
 padding:5px; box-shadow:0 5px 18px rgba(20,33,61,.07);
}
.nav-item {
 display:flex; align-items:center; justify-content:center;
 min-height:44px; border-radius:9px; text-decoration:none !important;
 color:#536075 !important; font-size:14px; font-weight:700;
}
.nav-item:hover {background:var(--cyan-soft); color:var(--cyan) !important;}
.nav-item.active {background:var(--navy); color:#fff !important;}


.nav-button button, .nav-active button {
    width:100%;
    min-height:44px !important;
    border-radius:9px !important;
    font-size:14px !important;
    font-weight:700 !important;
    transition:all .15s ease;
}

.nav-button button {
    background:transparent !important;
    color:#536075 !important;
    border:1px solid transparent !important;
}

.nav-button button:hover {
    background:#eaf7fc !important;
    color:#0785c1 !important;
    border-color:#d5edf6 !important;
}

.nav-active button {
    background:#14213d !important;
    color:#ffffff !important;
    border:1px solid #14213d !important;
    box-shadow:0 3px 10px rgba(20,33,61,.16);
}

.nav-active button:hover {
    background:#20375f !important;
    color:#ffffff !important;
    border-color:#20375f !important;
}

.page-title {color:var(--navy); font-size:30px; font-weight:850; margin:15px 0 3px;}
.page-subtitle {color:var(--muted); font-size:14px; margin-bottom:16px;}
.section-card,.tool-card {
 background:#fff; border:1px solid var(--line); border-radius:14px;
 padding:16px 19px; margin:9px 0 14px;
 box-shadow:0 2px 9px rgba(20,33,61,.035);
}
.tool-card {min-height:120px;}
.card-title {color:var(--navy); font-size:17px; font-weight:800; margin-bottom:6px;}
.card-text {color:#536075; font-size:14px; line-height:1.52;}
.result-title {color:var(--navy); font-size:19px; font-weight:850; margin:16px 0 7px;}

section[data-testid="stSidebar"] {background:#fff; border-right:1px solid var(--line);}
.sidebar-brand {color:var(--navy); font-size:20px; font-weight:850;}
.sidebar-subtitle {color:#8a94a4; font-size:10px; letter-spacing:1.2px;}
.contact-card {
 background:linear-gradient(145deg,var(--navy),var(--navy2));
 border-radius:15px; padding:18px; margin-top:22px;
 box-shadow:0 8px 20px rgba(20,33,61,.15);
}
.contact-name {color:#fff; font-size:18px; font-weight:850;}
.contact-role {color:#dce7f4; font-size:12px; line-height:1.55; margin-top:8px;}
.contact-companies {color:#fff; font-weight:800;}
.zalo {
 display:inline-block; margin-top:11px; padding:7px 11px;
 border-radius:8px; background:var(--cyan); color:#fff;
 font-size:12px; font-weight:800;
}
.sidebar-note {color:#7c8797; font-size:11px; line-height:1.5; margin-top:14px;}

div.stButton > button {min-height:40px; border-radius:8px; font-size:13px; font-weight:750;}
div.stButton > button[kind="primary"] {background:var(--cyan); border-color:var(--cyan); color:#fff;}
div[data-testid="stRadio"] label {font-size:14px !important; color:#465267 !important; font-weight:650 !important;}
div[data-testid="stMetric"] {background:#fff; border:1px solid var(--line); border-radius:11px; padding:10px 14px;}
div[data-testid="stDataFrame"] {border:1px solid var(--line); border-radius:10px; overflow:hidden;}
.footer {border-top:1px solid var(--line); margin-top:35px; padding-top:14px; color:#8b95a4; font-size:11px; text-align:center;}

@media(max-width:800px){
 .block-container{padding:12px 12px 35px;}
 .brand-name{font-size:23px;}
 .brand-logo{width:58px;height:58px;}
 .navbar{grid-template-columns:repeat(5,minmax(110px,1fr)); overflow-x:auto;}
 .nav-button button,.nav-active button{font-size:11px !important; min-height:40px !important; white-space:nowrap;}
 .page-title{font-size:25px;}
}
</style>
""", unsafe_allow_html=True)

def file_time(path):
    if not path.exists(): return None
    return datetime.fromtimestamp(path.stat().st_mtime).strftime("%d/%m/%Y %H:%M:%S")

def load_excel(path, sheet_name=None):
    if not path.exists(): return None
    try:
        if sheet_name:
            return pd.read_excel(path, sheet_name=sheet_name, engine="openpyxl")
        return pd.read_excel(path, engine="openpyxl")
    except Exception as e:
        st.error(f"Không đọc được {path.name}: {e}")
        return None

def run_script(key):
    script=SCRIPTS[key]
    if not script.exists():
        st.error(f"Không tìm thấy file: {script.name}")
        return False
    with st.spinner(f"Đang chạy {script.name}..."):
        try:
            result=subprocess.run([sys.executable,str(script)],cwd=str(BASE_DIR),text=True)
        except Exception as e:
            st.error(f"Lỗi khi chạy screener: {e}")
            return False
    if result.returncode != 0:
        st.error(f"Screener kết thúc với mã lỗi {result.returncode}.")
        return False
    return True

def status(key):
    p=OUTPUTS[key]
    if p.exists():
        st.caption(f"Cập nhật lần cuối: {file_time(p)}")
    else:
        st.caption("Chưa có kết quả")

def show_result(df,title,empty_text):
    if df is None:
        st.info(empty_text); return
    if df.empty:
        st.info("Không có mã đạt điều kiện."); return
    st.markdown(f'<div class="result-title">{title}</div>',unsafe_allow_html=True)
    st.metric("Số mã",len(df))
    st.dataframe(df,use_container_width=True,hide_index=True)

NAV={
 "overview":("🏠","Tổng quan"),
 "filters":("🔎","Bộ lọc"),
 "articles":("📝","Bài viết"),
 "recommend":("🎯","Khuyến nghị"),
 "about":("👤","About me"),
}

# Điều hướng bằng session_state + Streamlit button.
# Không dùng URL/query_params nên chuyển mục trong cùng tab,
# không mở tab/trang mới và không tạo thêm nhiều tab trên trình duyệt.
if "page" not in st.session_state:
    st.session_state.page = "overview"

page = st.session_state.page
if page not in NAV:
    page = "overview"
    st.session_state.page = page

st.sidebar.markdown(
 '<div class="sidebar-brand">NAM PHÙ THỊNH</div>'
 '<div class="sidebar-subtitle">STOCK ANALYSIS</div>',
 unsafe_allow_html=True
)
st.sidebar.markdown("""
<div class="contact-card">
 <div class="contact-name">Nam Phù Thịnh</div>
 <div class="contact-role">
  Hỗ trợ chăm sóc tại các công ty:<br>
  <span class="contact-companies">VPS · SSI · DNSE · TCBS</span>
 </div>
 <div class="zalo">Zalo: 0862718604</div>
</div>
<div class="sidebar-note">
 Công cụ hỗ trợ sàng lọc và phân tích cổ phiếu.<br><br>
 Kết quả không phải khuyến nghị đầu tư.
</div>
""",unsafe_allow_html=True)

# Logo thật bằng Streamlit để không phụ thuộc static serving.
h1,h2=st.columns([0.8,6])
with h1:
    if LOGO_FILE.exists():
        st.image(str(LOGO_FILE),width=70)
    else:
        st.markdown("📊")
with h2:
    st.markdown("""
<div class="brand-header">
 <div>
  <div class="brand-name">NAM PHÙ THỊNH</div>
  <div class="brand-tagline">Phân tích thị trường · Bộ lọc cổ phiếu · Khuyến nghị đầu tư</div>
 </div>
</div>
""",unsafe_allow_html=True)

st.markdown('<div class="nav-sticky"><div class="navbar">', unsafe_allow_html=True)

nav_cols = st.columns(5)

for col, (key, (icon, label)) in zip(nav_cols, NAV.items()):
    with col:
        active = "nav-active" if key == page else "nav-button"

        st.markdown(
            f'<div class="{active}">',
            unsafe_allow_html=True
        )

        if st.button(
            f"{icon}  {label}",
            key=f"nav_{key}",
            use_container_width=True
        ):
            st.session_state.page = key
            st.rerun()

        st.markdown(
            '</div>',
            unsafe_allow_html=True
        )

st.markdown('</div></div>', unsafe_allow_html=True)

if page=="overview":
    st.markdown('<div class="page-title">Tổng quan</div><div class="page-subtitle">Không gian phân tích và sàng lọc cổ phiếu của Nam Phù Thịnh.</div>',unsafe_allow_html=True)
    st.markdown('<div class="section-card"><div class="card-title">Chào mừng bạn</div><div class="card-text">Website tập trung vào các công cụ sàng lọc kỹ thuật và dữ liệu cổ phiếu. Vào <b>Bộ lọc</b> để tìm tín hiệu, <b>Bài viết</b> để xem phân tích và <b>Khuyến nghị</b> để theo dõi các ý tưởng đầu tư.</div></div>',unsafe_allow_html=True)
    c1,c2,c3=st.columns(3)
    for col,title,text in [
        (c1,"📈 Phân kỳ dương","Tìm phân kỳ dương MACD trên khung 1H và 1D."),
        (c2,"📊 Volume đột biến","Tìm mã đạt cả 3 điều kiện thanh khoản và giá trên MA9 tuần."),
        (c3,"💰 Cổ tức","Lọc cổ phiếu có cổ tức tiền mặt và Dividend Yield theo tiêu chí."),
    ]:
        with col:
            st.markdown(f'<div class="tool-card"><div class="card-title">{title}</div><div class="card-text">{text}</div></div>',unsafe_allow_html=True)

elif page=="filters":
    st.markdown('<div class="page-title">🔎 Bộ lọc cổ phiếu</div><div class="page-subtitle">Các công cụ sàng lọc phục vụ quá trình tìm kiếm và đánh giá cổ phiếu.</div>',unsafe_allow_html=True)
    filter_type=st.radio("CHỌN BỘ LỌC",["📈 Phân kỳ dương","📊 Volume đột biến","💰 Cổ tức"],horizontal=True)

    if filter_type=="📈 Phân kỳ dương":
        st.markdown('<div class="section-card"><div class="card-title">📈 Phân kỳ dương MACD</div><div class="card-text">Giá tạo đáy sau thấp hơn đáy trước, nhưng MACD tạo đáy sau cao hơn đáy trước. Đây là dấu hiệu cho thấy động lượng giảm có thể đang suy yếu. Đây là bộ lọc tín hiệu, không phải tín hiệu mua độc lập.</div></div>',unsafe_allow_html=True)
        timeframe=st.radio("KHUNG THỜI GIAN",["1H","1D"],horizontal=True)
        key="macd_1h" if timeframe=="1H" else "macd_1d"
        c1,c2=st.columns([1.35,5])
        with c1:
            if st.button(f"🔄 Cập nhật {timeframe}",type="primary",use_container_width=True):
                if run_script(key): st.rerun()
        with c2: status(key)
        df=load_excel(OUTPUTS[key])
        show_result(df,f"📌 Kết quả phân kỳ dương {timeframe}",f"Chưa có file kết quả {timeframe}. Nhấn Cập nhật {timeframe} để chạy.")

    elif filter_type=="📊 Volume đột biến":
        st.markdown('<div class="section-card"><div class="card-title">📊 Thanh khoản tuần vượt trội</div><div class="card-text">Chỉ hiển thị cổ phiếu đạt <b>đồng thời cả 3 điều kiện</b>: thanh khoản tuần &gt; 1.000.000 cổ; thanh khoản tuần cao hơn trung bình 5 tuần trước ít nhất 30%; và giá hiện tại &gt; MA9 tuần.</div></div>',unsafe_allow_html=True)
        c1,c2=st.columns([1.35,5])
        with c1:
            if st.button("🔄 Cập nhật Volume",type="primary",use_container_width=True):
                if run_script("volume"): st.rerun()
        with c2: status("volume")
        df=load_excel(OUTPUTS["volume"],"Mã đạt")
        show_result(df,"📌 Các mã đạt cả 3 điều kiện","Chưa có kết quả Volume. Nhấn Cập nhật Volume để chạy.")

    else:
        st.markdown('<div class="section-card"><div class="card-title">💰 Bộ lọc cổ tức tiền mặt</div><div class="card-text">Xét tổng cổ tức tiền mặt có ngày KHQ trong năm xét và lọc các cổ phiếu có Dividend Yield lớn hơn 6,5%.</div></div>',unsafe_allow_html=True)
        c1,c2=st.columns([1.35,5])
        with c1:
            if st.button("🔄 Cập nhật cổ tức",type="primary",use_container_width=True):
                if run_script("dividend"): st.rerun()
        with c2: status("dividend")
        df=load_excel(OUTPUTS["dividend"])
        if df is not None and "Kết quả" in df.columns:
            df=df[df["Kết quả"].astype(str).str.upper().eq("ĐẠT")].copy()
        show_result(df,"📌 Các mã đạt tiêu chí cổ tức","Chưa có kết quả cổ tức. Nhấn Cập nhật cổ tức để chạy.")

elif page=="articles":
    st.markdown('<div class="page-title">📝 Bài viết</div><div class="page-subtitle">Phân tích thị trường, cổ phiếu và kiến thức đầu tư.</div>',unsafe_allow_html=True)
    st.markdown('<div class="section-card"><div class="card-title">Nội dung đang được phát triển</div><div class="card-text">Đây sẽ là khu vực dành cho các bài viết và phân tích của Nam Phù Thịnh. Nội dung có thể bổ sung sau mà không ảnh hưởng đến các bộ lọc.</div></div>',unsafe_allow_html=True)

elif page=="recommend":
    st.markdown('<div class="page-title">🎯 Khuyến nghị</div><div class="page-subtitle">Các ý tưởng và quan điểm đầu tư của Nam Phù Thịnh.</div>',unsafe_allow_html=True)
    st.markdown('<div class="section-card"><div class="card-title">Khu vực khuyến nghị</div><div class="card-text">Phần này sẽ được phát triển thành khu vực theo dõi mã cổ phiếu, luận điểm, vùng mua, mục tiêu, quản trị rủi ro và trạng thái vị thế.</div></div>',unsafe_allow_html=True)

elif page=="about":
    st.markdown('<div class="page-title">👤 About me</div><div class="page-subtitle">Thông tin về Nam Phù Thịnh.</div>',unsafe_allow_html=True)
    st.markdown('<div class="section-card"><div class="card-title">Nam Phù Thịnh</div><div class="card-text">Nội dung giới thiệu cá nhân sẽ được bổ sung sau.</div></div>',unsafe_allow_html=True)
    st.markdown('<div class="section-card"><div class="card-title">Liên hệ</div><div class="card-text"><b>Hỗ trợ chăm sóc tại:</b> VPS · SSI · DNSE · TCBS<br><b>Zalo:</b> 0862718604</div></div>',unsafe_allow_html=True)

st.markdown('<div class="footer">NAM PHÙ THỊNH · STOCK ANALYSIS · Kết quả sàng lọc không phải khuyến nghị đầu tư</div>',unsafe_allow_html=True)