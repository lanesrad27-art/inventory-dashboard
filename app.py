"""
app.py
Dashboard Inventory Control — dengan fix desimal + login multi-user
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import hashlib

from database import (
    load_stock_status, load_transactions,
    load_categories, load_suppliers,
    add_transaction, update_product_demand,
    get_engine,
)
from inventory_calculations import (
    calculate_eoq, calculate_rop,
    classify_abc, calculate_turnover,
    calculate_all_metrics,
)
from sqlalchemy import text

# ──────────────────────────────────────────
# Konfigurasi halaman
# ──────────────────────────────────────────
st.set_page_config(
    page_title="Inventory Control Dashboard",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.metric-card { background:#f8f9fa; border-radius:10px; padding:1rem 1.2rem; border-left:4px solid #4CAF50; }
.status-kritis  { color:#d32f2f; font-weight:600; }
.status-reorder { color:#f57c00; font-weight:600; }
.status-aman    { color:#388e3c; font-weight:600; }
div[data-testid="stMetricValue"] { font-size:1.8rem; }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════
# AUTH — Login Multi-User
# ══════════════════════════════════════════

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def create_users_table():
    engine = get_engine()
    if engine is None:
        return
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS inventory_users (
                id          SERIAL PRIMARY KEY,
                username    VARCHAR(50) UNIQUE NOT NULL,
                password    VARCHAR(64) NOT NULL,
                role        VARCHAR(10) DEFAULT 'viewer'
                            CHECK (role IN ('admin','viewer')),
                full_name   VARCHAR(100),
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        # Buat akun admin default jika tabel kosong
        conn.execute(text("""
            INSERT INTO inventory_users (username, password, role, full_name)
            VALUES ('admin', :pw, 'admin', 'Administrator')
            ON CONFLICT (username) DO NOTHING
        """), {"pw": hash_password("admin123")})

def login_user(username: str, password: str):
    engine = get_engine()
    if engine is None:
        return None
    try:
        df = pd.read_sql(
            "SELECT username, role, full_name FROM inventory_users "
            "WHERE username = %(u)s AND password = %(p)s",
            engine,
            params={"u": username, "p": hash_password(password)}
        )
        if not df.empty:
            return df.iloc[0].to_dict()
    except Exception:
        pass
    return None

def register_user(username: str, password: str, full_name: str, role: str) -> tuple:
    engine = get_engine()
    if engine is None:
        return False, "Database tidak tersedia."
    try:
        with engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO inventory_users (username, password, role, full_name)
                VALUES (:u, :p, :r, :n)
            """), {"u": username, "p": hash_password(password), "r": role, "n": full_name})
        return True, "User berhasil dibuat!"
    except Exception as e:
        return False, f"Username sudah ada atau error: {e}"

def load_all_users() -> pd.DataFrame:
    engine = get_engine()
    if engine is None:
        return pd.DataFrame()
    return pd.read_sql(
        "SELECT id, username, full_name, role, created_at FROM inventory_users ORDER BY created_at",
        engine
    )

def delete_user(user_id: int) -> bool:
    engine = get_engine()
    if engine is None:
        return False
    try:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM inventory_users WHERE id = :id"), {"id": user_id})
        return True
    except Exception:
        return False

# Init tabel & session state
try:
    create_users_table()
except Exception:
    pass

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user = None

# ── Halaman Login ──────────────────────────
if not st.session_state.logged_in:
    st.title("🔐 Inventory Control — Login")
    st.markdown("### PPIC Dashboard System")
    st.divider()

    col_form, col_info = st.columns([1, 1])
    with col_form:
        with st.form("form_login"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("🚀 Login", type="primary", use_container_width=True)

        if submitted:
            user = login_user(username, password)
            if user:
                st.session_state.logged_in = True
                st.session_state.user = user
                st.rerun()
            else:
                st.error("Username atau password salah!")

    with col_info:
        st.info("""
        **Akun default:**
        - Username: `admin`
        - Password: `admin123`

        Ganti password setelah login pertama.
        """)
        st.success("✅ Database: PostgreSQL (Supabase)")
    st.stop()


# ══════════════════════════════════════════
# SUDAH LOGIN — Header
# ══════════════════════════════════════════
user = st.session_state.user
is_admin = user["role"] == "admin"

col_h1, col_h2, col_h3 = st.columns([3, 1, 1])
with col_h1:
    st.title("📦 Inventory Control Dashboard")
with col_h2:
    role_badge = "🔑 Admin" if is_admin else "👁️ Viewer"
    st.metric("User", f"{user['username']} ({role_badge})")
with col_h3:
    if st.button("🚪 Logout", use_container_width=True):
        st.session_state.logged_in = False
        st.session_state.user = None
        st.rerun()

st.divider()


# ──────────────────────────────────────────
# Sidebar navigasi & filter
# ──────────────────────────────────────────
with st.sidebar:
    st.title("📦 Inventory Control")
    st.caption(f"PPIC Dashboard System")
    st.caption(f"Login sebagai: **{user['username']}** ({user['role']})")
    st.divider()

    menu_items = ["🏠 Dashboard", "📋 Data Barang", "🔄 Transaksi", "🧮 Kalkulator EOQ/ROP"]
    if is_admin:
        menu_items.append("👥 Kelola User")

    page = st.radio("Menu", menu_items, label_visibility="collapsed")

    st.divider()
    st.subheader("Filter")
    filter_category = st.selectbox(
        "Kategori",
        ["Semua"] + ["Bahan Baku", "Komponen", "Consumable", "Spare Part"],
    )
    filter_status = st.multiselect(
        "Status stok",
        ["AMAN", "REORDER", "KRITIS"],
        default=["AMAN", "REORDER", "KRITIS"],
    )
    filter_abc = st.multiselect(
        "Kelas ABC", ["A", "B", "C"], default=["A", "B", "C"],
    )


# ──────────────────────────────────────────
# Helper format angka — FIX DESIMAL
# ──────────────────────────────────────────
def fmt_int(val) -> str:
    """Format angka jadi integer tanpa desimal."""
    try:
        return f"{int(round(float(val))):,}"
    except Exception:
        return str(val)

def fmt_rp(val) -> str:
    """Format nilai Rupiah konsisten: Rp 2.380.000"""
    try:
        v = int(round(float(val)))
        return f"Rp {v:,}".replace(",", ".")
    except Exception:
        return str(val)


# ──────────────────────────────────────────
# Load data
# ──────────────────────────────────────────
df_raw = load_stock_status()

if df_raw.empty:
    df_raw = pd.DataFrame({
        "id": range(1, 11),
        "sku": ["BM-001","BM-002","KP-001","KP-002","KP-003",
                "CN-001","CN-002","SP-001","SP-002","BM-003"],
        "name": ["Plat Besi 3mm","Baja Hollow 40x40","Baut M8 x 25","Mur Hex M10",
                 "Seal Karet 10mm","Cat Primer Abu","Elektroda Las 3.2mm",
                 "V-Belt A-48","Bearing 6205","Pipa Galvanis 1 inch"],
        "category": ["Bahan Baku","Bahan Baku","Komponen","Komponen","Komponen",
                     "Consumable","Consumable","Spare Part","Spare Part","Bahan Baku"],
        "supplier": ["PT Baja Utama"]*3 + ["CV Maju Jaya"]*4 + ["UD Teknik Makmur"]*3,
        "unit": ["lembar","batang","pcs","pcs","pcs","kg","kg","pcs","pcs","batang"],
        "current_stock": [42,125,1250,180,680,95,380,15,28,67],
        "safety_stock":  [80,50,500,250,200,100,150,10,15,30],
        "annual_demand": [1200,800,15000,12000,5000,600,2400,120,180,500],
        "unit_cost":     [185000,95000,850,650,4500,35000,28000,125000,85000,145000],
        "ordering_cost": [75000]*10,
        "holding_cost_pct": [20]*10,
        "lead_time_days": [5,5,7,7,3,3,7,3,5,5],
        "abc_class": ["A","A","C","C","B","B","B","A","A","B"],
        "eoq":  [88,80,707,702,235,65,185,31,46,64],
        "rop":  [97,61,788,415,219,108,301,12,17,39],
        "stock_value": [7770000,11875000,1062500,117000,3060000,
                        3325000,10640000,1875000,2380000,9715000],
        "status": ["KRITIS","AMAN","AMAN","REORDER","AMAN",
                   "REORDER","AMAN","AMAN","AMAN","AMAN"],
    })
    st.info("Mode demo — database belum terhubung.", icon="ℹ️")

df = df_raw.copy()
if filter_category != "Semua":
    df = df[df["category"] == filter_category]
if filter_status:
    df = df[df["status"].isin(filter_status)]
if filter_abc:
    df = df[df["abc_class"].isin(filter_abc)]


# ══════════════════════════════════════════
# HALAMAN: DASHBOARD
# ══════════════════════════════════════════
if page == "🏠 Dashboard":
    st.subheader("🏠 Inventory Control Dashboard")
    st.caption(f"Update: {datetime.now().strftime('%d %B %Y, %H:%M')}")
    st.divider()

    col1, col2, col3, col4, col5 = st.columns(5)
    total_sku   = len(df_raw)
    total_value = df_raw["stock_value"].sum()
    n_kritis    = len(df_raw[df_raw["status"] == "KRITIS"])
    n_reorder   = len(df_raw[df_raw["status"] == "REORDER"])
    n_aman      = len(df_raw[df_raw["status"] == "AMAN"])

    col1.metric("Total SKU", total_sku)
    col2.metric("Nilai Stok", f"Rp {total_value/1e6:.1f}jt")
    col3.metric("Stok Aman", n_aman, delta=f"{n_aman/total_sku*100:.0f}%")
    col4.metric("Perlu Reorder", n_reorder,
                delta=f"-{n_reorder}" if n_reorder > 0 else "0", delta_color="inverse")
    col5.metric("Stok Kritis", n_kritis,
                delta=f"-{n_kritis}" if n_kritis > 0 else "0", delta_color="inverse")

    st.divider()
    col_left, col_right = st.columns([1.5, 1])

    with col_left:
        st.subheader("Status stok per barang")
        df_chart = df_raw.copy()
        df_chart["stock_pct"] = (df_chart["current_stock"] / df_chart["rop"] * 100).clip(0, 200)
        color_map = {"AMAN": "#4CAF50", "REORDER": "#FF9800", "KRITIS": "#f44336"}
        fig = px.bar(
            df_chart.sort_values("stock_pct"),
            x="stock_pct", y="name", color="status",
            color_discrete_map=color_map, orientation="h",
            labels={"stock_pct": "Stok vs ROP (%)", "name": ""},
            height=380,
        )
        fig.add_vline(x=100, line_dash="dash", line_color="gray",
                      annotation_text="ROP", annotation_position="top right")
        fig.update_layout(margin=dict(l=0,r=10,t=10,b=30), showlegend=True,
                          plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.subheader("Distribusi nilai stok (ABC)")
        abc_summary = df_raw.groupby("abc_class")["stock_value"].sum().reset_index()
        fig_pie = px.pie(
            abc_summary, values="stock_value", names="abc_class",
            color="abc_class",
            color_discrete_map={"A":"#d32f2f","B":"#f57c00","C":"#388e3c"},
            hole=0.4, height=250,
        )
        fig_pie.update_traces(textposition="inside", textinfo="percent+label")
        fig_pie.update_layout(showlegend=False, margin=dict(l=0,r=0,t=10,b=0),
                               paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_pie, use_container_width=True)

        abc_tbl = df_raw.groupby("abc_class").agg(
            jumlah_sku=("sku","count"), total_nilai=("stock_value","sum")
        ).reset_index()
        abc_tbl["total_nilai"] = abc_tbl["total_nilai"].apply(lambda x: f"Rp {x/1e6:.2f}jt")
        st.dataframe(abc_tbl, use_container_width=True, hide_index=True)

    df_alert = df_raw[df_raw["status"].isin(["KRITIS","REORDER"])]
    if not df_alert.empty:
        st.divider()
        st.subheader(f"⚠️ Perlu tindakan ({len(df_alert)} barang)")
        for _, row in df_alert.iterrows():
            icon    = "🔴" if row["status"] == "KRITIS" else "🟡"
            deficit = int(row["rop"] - row["current_stock"])
            st.markdown(
                f"{icon} **{row['name']}** ({row['sku']}) — "
                f"Stok: **{fmt_int(row['current_stock'])} {row['unit']}** | "
                f"ROP: {fmt_int(row['rop'])} | EOQ: {fmt_int(row['eoq'])} | "
                f"Kekurangan: **{deficit} {row['unit']}**"
            )


# ══════════════════════════════════════════
# HALAMAN: DATA BARANG — FIX DESIMAL
# ══════════════════════════════════════════
elif page == "📋 Data Barang":
    st.subheader("📋 Data Barang")

    def color_status(val):
        colors = {"KRITIS":"background-color:#ffcdd2",
                  "REORDER":"background-color:#fff9c4",
                  "AMAN":"background-color:#c8e6c9"}
        return colors.get(val, "")

    display_cols = ["sku","name","category","unit",
                    "current_stock","safety_stock","rop","eoq",
                    "stock_value","abc_class","status"]
    df_display = df[display_cols].copy()

    # ── FIX: bulatkan semua kolom numerik ──
    for col in ["current_stock","safety_stock","rop","eoq"]:
        df_display[col] = df_display[col].apply(lambda x: int(round(float(x))))

    # ── FIX: format Rp konsisten ──
    df_display["stock_value"] = df_display["stock_value"].apply(fmt_rp)

    st.dataframe(
        df_display.style.map(color_status, subset=["status"]),
        use_container_width=True, height=450, hide_index=True,
        column_config={
            "sku":           st.column_config.TextColumn("SKU"),
            "name":          st.column_config.TextColumn("Nama Barang"),
            "category":      st.column_config.TextColumn("Kategori"),
            "unit":          st.column_config.TextColumn("Satuan"),
            "current_stock": st.column_config.NumberColumn("Stok Saat Ini"),
            "safety_stock":  st.column_config.NumberColumn("Safety Stock"),
            "rop":           st.column_config.NumberColumn("ROP"),
            "eoq":           st.column_config.NumberColumn("EOQ"),
            "stock_value":   st.column_config.TextColumn("Nilai Stok"),
            "abc_class":     st.column_config.TextColumn("Kelas ABC"),
            "status":        st.column_config.TextColumn("Status"),
        }
    )

    st.download_button(
        "⬇️ Download Excel",
        data=df_display.to_csv(index=False).encode("utf-8"),
        file_name=f"inventory_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
    )


# ══════════════════════════════════════════
# HALAMAN: TRANSAKSI
# ══════════════════════════════════════════
elif page == "🔄 Transaksi":
    st.subheader("🔄 Transaksi Stok")
    tab_riwayat, tab_tambah = st.tabs(["Riwayat Transaksi", "Tambah Transaksi"])

    with tab_riwayat:
        days = st.slider("Tampilkan transaksi", 7, 180, 90, step=7, format="%d hari terakhir")
        df_txn = load_transactions(days)
        if df_txn.empty:
            st.info("Belum ada transaksi.")
        else:
            df_txn["transaction_date"] = pd.to_datetime(
                df_txn["transaction_date"]).dt.strftime("%d/%m/%Y")
            df_daily = (df_txn.groupby(["transaction_date","transaction_type"])["quantity"]
                        .sum().reset_index())
            if not df_daily.empty:
                fig_line = px.bar(
                    df_daily, x="transaction_date", y="quantity",
                    color="transaction_type",
                    color_discrete_map={"IN":"#4CAF50","OUT":"#f44336"},
                    labels={"transaction_date":"Tanggal","quantity":"Jumlah","transaction_type":"Tipe"},
                    title="Pergerakan stok harian", height=260,
                )
                fig_line.update_layout(plot_bgcolor="rgba(0,0,0,0)",
                                       paper_bgcolor="rgba(0,0,0,0)",
                                       margin=dict(l=0,r=0,t=35,b=0))
                st.plotly_chart(fig_line, use_container_width=True)
            st.dataframe(df_txn, use_container_width=True, hide_index=True, height=320)

    with tab_tambah:
        if not is_admin:
            st.warning("Hanya Admin yang bisa menambah transaksi.")
        else:
            st.subheader("Input Transaksi Baru")
            with st.form("form_transaksi"):
                col_a, col_b = st.columns(2)
                with col_a:
                    product_opts = dict(zip(df_raw["name"]+" ("+df_raw["sku"]+")", df_raw["id"]))
                    selected_product = st.selectbox("Barang", list(product_opts.keys()))
                    txn_type = st.radio("Tipe", ["IN (Masuk)","OUT (Keluar)"], horizontal=True)
                    quantity = st.number_input("Jumlah", min_value=1, value=100)
                with col_b:
                    unit_price = st.number_input("Harga satuan (Rp)", min_value=0, value=0)
                    ref_no     = st.text_input("No. Referensi (PO/DO/SO)")
                    notes      = st.text_area("Catatan", height=80)
                submitted = st.form_submit_button("💾 Simpan Transaksi", type="primary")
                if submitted:
                    pid   = product_opts[selected_product]
                    ttype = "IN" if "IN" in txn_type else "OUT"
                    ok    = add_transaction(pid, ttype, quantity, unit_price, ref_no, notes)
                    if ok:
                        st.success("Transaksi berhasil disimpan!")
                        st.rerun()


# ══════════════════════════════════════════
# HALAMAN: KALKULATOR EOQ/ROP
# ══════════════════════════════════════════
elif page == "🧮 Kalkulator EOQ/ROP":
    st.subheader("🧮 Kalkulator EOQ & ROP")
    st.caption("Hitung jumlah pesan optimal dan titik reorder untuk satu produk.")

    col_form, col_result = st.columns([1, 1])
    with col_form:
        st.subheader("Input Parameter")
        annual_demand    = st.number_input("Kebutuhan per tahun (unit)", 1, 1000000, 1200)
        ordering_cost    = st.number_input("Biaya sekali pesan (Rp)", 1000, 10000000, 75000, step=1000)
        unit_cost        = st.number_input("Harga beli per unit (Rp)", 100, 100000000, 185000, step=1000)
        holding_cost_pct = st.slider("Biaya simpan per tahun (%)", 5, 50, 20)
        st.divider()
        lead_time    = st.number_input("Lead time supplier (hari)", 1, 90, 5)
        safety_stock = st.number_input("Safety stock (unit)", 0, 10000, 80)

    with col_result:
        st.subheader("Hasil Kalkulasi")
        eoq_res = calculate_eoq(annual_demand, ordering_cost, unit_cost, holding_cost_pct)
        rop_res = calculate_rop(annual_demand, lead_time, safety_stock)

        st.markdown("**EOQ — Economic Order Quantity**")
        c1, c2, c3 = st.columns(3)
        c1.metric("EOQ (unit)", f"{eoq_res['eoq']:,}")
        c2.metric("Pesan/tahun", f"{eoq_res['orders_per_year']}x")
        c3.metric("Interval", f"{eoq_res['cycle_time_days']} hari")

        st.markdown("**Biaya tahunan (Rp)**")
        c4, c5, c6 = st.columns(3)
        c4.metric("Biaya pesan",  fmt_rp(eoq_res['total_order_cost']))
        c5.metric("Biaya simpan", fmt_rp(eoq_res['total_holding_cost']))
        c6.metric("Total",        fmt_rp(eoq_res['total_annual_cost']))

        st.divider()
        st.markdown("**ROP — Reorder Point**")
        c7, c8 = st.columns(2)
        c7.metric("ROP (unit)", f"{rop_res['rop']:,}")
        c8.metric("Demand saat lead time", f"{rop_res['demand_during_lead_time']:,}")
        st.caption(
            f"Artinya: saat stok turun ke **{rop_res['rop']:,} unit**, "
            f"segera pesan **{eoq_res['eoq']:,} unit**."
        )

        st.divider()
        st.markdown("**Grafik pola stok (Sawtooth Model)**")
        orders = int(eoq_res["orders_per_year"])
        cycle  = eoq_res["cycle_time_days"]
        t, s   = [], []
        for i in range(min(orders, 6)):
            t += [i*cycle, (i+1)*cycle - 0.01]
            s += [eoq_res["eoq"] + safety_stock, safety_stock]

        fig_saw = go.Figure()
        fig_saw.add_trace(go.Scatter(x=t, y=s, mode="lines", name="Stok",
                                     line=dict(color="#1565C0", width=2)))
        fig_saw.add_hline(y=rop_res["rop"], line_dash="dash", line_color="#f57c00",
                          annotation_text=f"ROP = {rop_res['rop']}", annotation_position="right")
        fig_saw.add_hline(y=safety_stock, line_dash="dot", line_color="#d32f2f",
                          annotation_text=f"Safety stock = {safety_stock}", annotation_position="right")
        fig_saw.update_layout(
            xaxis_title="Hari", yaxis_title="Stok (unit)", height=220,
            margin=dict(l=0,r=100,t=10,b=30),
            plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", showlegend=False,
        )
        st.plotly_chart(fig_saw, use_container_width=True)


# ══════════════════════════════════════════
# HALAMAN: KELOLA USER (Admin only)
# ══════════════════════════════════════════
elif page == "👥 Kelola User":
    if not is_admin:
        st.error("Akses ditolak. Hanya Admin yang bisa membuka halaman ini.")
        st.stop()

    st.subheader("👥 Kelola User")
    tab_list, tab_add = st.tabs(["Daftar User", "Tambah User"])

    with tab_list:
        df_users = load_all_users()
        if df_users.empty:
            st.info("Belum ada user.")
        else:
            df_users["created_at"] = pd.to_datetime(df_users["created_at"]).dt.strftime("%d/%m/%Y %H:%M")
            st.dataframe(df_users.rename(columns={
                "id":"ID","username":"Username","full_name":"Nama Lengkap",
                "role":"Role","created_at":"Dibuat"
            }), use_container_width=True, hide_index=True)

            st.divider()
            st.subheader("Hapus User")
            user_to_del = st.selectbox(
                "Pilih user yang akan dihapus",
                [f"{r['username']} ({r['full_name']})" for _, r in df_users.iterrows()
                 if r["username"] != user["username"]]
            )
            if st.button("🗑️ Hapus User", type="secondary"):
                uid = df_users[df_users["username"] == user_to_del.split(" (")[0]]["id"].values
                if len(uid) > 0 and delete_user(int(uid[0])):
                    st.success(f"User {user_to_del} berhasil dihapus!")
                    st.rerun()

    with tab_add:
        st.subheader("Tambah User Baru")
        with st.form("form_add_user"):
            col1, col2 = st.columns(2)
            with col1:
                new_username  = st.text_input("Username *")
                new_fullname  = st.text_input("Nama Lengkap")
            with col2:
                new_password  = st.text_input("Password *", type="password")
                new_role      = st.selectbox("Role", ["viewer","admin"])
            add_btn = st.form_submit_button("➕ Tambah User", type="primary")

        if add_btn:
            if not new_username or not new_password:
                st.error("Username dan password wajib diisi!")
            else:
                ok, msg = register_user(new_username, new_password, new_fullname, new_role)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)