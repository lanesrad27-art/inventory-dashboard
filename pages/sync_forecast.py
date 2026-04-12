"""
pages/sync_forecast.py
Halaman sinkronisasi hasil PPIC Forecasting → annual_demand di Inventory.

Letakkan di: inventory_dashboard/pages/sync_forecast.py
Streamlit otomatis mendeteksinya sebagai halaman baru.
"""

import streamlit as st
import pandas as pd
from sqlalchemy import text
from database import get_engine

st.set_page_config(
    page_title="Sync Forecast → Inventory",
    page_icon="🔗",
    layout="wide",
)

# ── Proteksi login ──
if not st.session_state.get("logged_in", False):
    st.error("🔒 Halaman ini membutuhkan login.")
    st.page_link("app.py", label="Kembali ke halaman login", icon="🏠")
    st.stop()

# ── Cek role ──
_user     = st.session_state.get("user", {})
_is_admin = _user.get("role") == "admin"

st.title("🔗 Sinkronisasi Forecast ke Inventory")
st.caption(
    "Ambil hasil forecast terbaru dari PPIC Forecasting System "
    "dan update kolom `annual_demand` di Inventory Dashboard."
)


# ──────────────────────────────────────────
# Load data dari view v_demand_sync
# ──────────────────────────────────────────
@st.cache_data(ttl=30)
def load_sync_preview() -> pd.DataFrame:
    engine = get_engine()
    if engine is None:
        return pd.DataFrame()
    try:
        return pd.read_sql("SELECT * FROM v_demand_sync ORDER BY sku", engine)
    except Exception as e:
        st.error(f"Gagal membaca view v_demand_sync: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=30)
def load_forecast_history() -> pd.DataFrame:
    """Riwayat semua sesi forecast yang pernah tersimpan."""
    engine = get_engine()
    if engine is None:
        return pd.DataFrame()
    try:
        query = """
            SELECT
                DATE_TRUNC('minute', forecast_date) AS sesi,
                product_sku,
                product_name,
                COUNT(bulan_ke)                     AS jumlah_periode,
                ROUND(AVG(prediksi_demand), 0)      AS rata_demand_bulanan,
                ROUND(AVG(model_mape), 2)           AS mape,
                MAX(forecast_date)                  AS waktu
            FROM forecast_results
            GROUP BY 1, 2, 3
            ORDER BY waktu DESC
            LIMIT 50
        """
        return pd.read_sql(query, engine)
    except Exception:
        return pd.DataFrame()


def sync_demand_to_inventory(skus: list) -> tuple[int, list]:
    """
    Update annual_demand di tabel products berdasarkan view v_demand_sync.
    Hanya update SKU yang ada di list `skus`.

    Return: (jumlah berhasil, list sku yang gagal)
    """
    engine = get_engine()
    if engine is None:
        return 0, skus

    df = load_sync_preview()
    if df.empty:
        return 0, skus

    df_target = df[df["sku"].isin(skus)]
    success, failed = 0, []

    with engine.begin() as conn:
        for _, row in df_target.iterrows():
            try:
                conn.execute(text("""
                    UPDATE products
                    SET annual_demand = :demand,
                        updated_at   = CURRENT_TIMESTAMP
                    WHERE id = :pid
                """), {
                    "demand": float(row["annual_demand_baru"]),
                    "pid":    int(row["product_id"]),
                })
                success += 1
            except Exception:
                failed.append(row["sku"])

    st.cache_data.clear()
    return success, failed


def save_forecast_to_db(rows: list[dict]) -> bool:
    """
    Simpan hasil forecast dari PPIC ke tabel forecast_results.
    Dipanggil dari PPIC Forecasting System setelah training selesai.

    Parameter rows: list of dict dengan key:
        product_sku, product_name, bulan_ke,
        prediksi_demand, model_mape, window_size
    """
    engine = get_engine()
    if engine is None:
        return False
    try:
        with engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO forecast_results
                    (product_sku, product_name, bulan_ke,
                     prediksi_demand, model_mape, window_size)
                VALUES
                    (:product_sku, :product_name, :bulan_ke,
                     :prediksi_demand, :model_mape, :window_size)
            """), rows)
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Gagal simpan forecast: {e}")
        return False


# ──────────────────────────────────────────
# UI
# ──────────────────────────────────────────
tab_sync, tab_manual, tab_history = st.tabs([
    "🔄 Sinkronisasi Otomatis",
    "✍️ Input Manual Forecast",
    "📋 Riwayat Forecast",
])


# ── Tab 1: Sinkronisasi otomatis ──────────
with tab_sync:
    st.subheader("Preview perubahan annual demand")
    st.caption(
        "Tabel di bawah menunjukkan perbandingan `annual_demand` lama "
        "vs hasil forecast terbaru. Centang barang yang ingin diupdate."
    )

    df_sync = load_sync_preview()

    if df_sync.empty:
        st.warning(
            "Belum ada data forecast di database. "
            "Pastikan PPIC Forecasting System sudah menyimpan hasil ke tabel "
            "`forecast_results`, atau gunakan tab **Input Manual Forecast** di atas."
        )
    else:
        # Tambah kolom checkbox & format tampilan
        df_display = df_sync.copy()
        df_display["pilih"]   = True   # default semua dicentang
        df_display["selisih_pct"] = (
            df_display["selisih_demand"] / df_display["annual_demand_lama"] * 100
        ).round(1).astype(str) + "%"

        # Warna selisih
        def color_selisih(val):
            try:
                v = float(val.replace("%", ""))
                if abs(v) < 5:   return "color: var(--color-text-success)"
                if abs(v) < 20:  return "color: var(--color-text-warning)"
                return "color: var(--color-text-danger)"
            except Exception:
                return ""

        edited = st.data_editor(
            df_display[[
                "pilih", "sku", "product_name",
                "annual_demand_lama", "annual_demand_baru",
                "selisih_demand", "selisih_pct",
                "mape", "forecast_date", "jumlah_periode",
            ]],
            use_container_width=True,
            column_config={
                "pilih":             st.column_config.CheckboxColumn("Sync?", width="small"),
                "sku":               st.column_config.TextColumn("SKU", disabled=True),
                "product_name":      st.column_config.TextColumn("Nama barang", disabled=True),
                "annual_demand_lama":st.column_config.NumberColumn("Demand lama", disabled=True),
                "annual_demand_baru":st.column_config.NumberColumn("Demand baru", disabled=True),
                "selisih_demand":    st.column_config.NumberColumn("Selisih (unit)", disabled=True),
                "selisih_pct":       st.column_config.TextColumn("Selisih (%)", disabled=True),
                "mape":              st.column_config.NumberColumn("MAPE (%)", disabled=True),
                "forecast_date":     st.column_config.DatetimeColumn("Tgl forecast", disabled=True),
                "jumlah_periode":    st.column_config.NumberColumn("Periode", disabled=True),
            },
            hide_index=True,
            key="sync_editor",
        )

        # Summary
        dipilih = edited[edited["pilih"] == True]
        col1, col2, col3 = st.columns(3)
        col1.metric("Total barang terdeteksi", len(df_sync))
        col2.metric("Akan disync", len(dipilih))
        col3.metric(
            "Rata-rata MAPE",
            f"{df_sync['mape'].mean():.1f}%" if not df_sync.empty else "-"
        )

        st.divider()
        col_btn, col_note = st.columns([1, 2])
        with col_btn:
            sync_btn = st.button(
                f"🔄 Sync {len(dipilih)} barang ke Inventory",
                type="primary",
                use_container_width=True,
                disabled=len(dipilih) == 0,
            )
        with col_note:
            st.caption(
                "Proses ini akan mengupdate kolom `annual_demand` di tabel `products`. "
                "EOQ dan ROP akan dihitung ulang secara otomatis di dashboard utama."
            )

        if sync_btn:
            skus_to_sync = dipilih["sku"].tolist()
            with st.spinner(f"Mengupdate {len(skus_to_sync)} barang..."):
                n_ok, failed = sync_demand_to_inventory(skus_to_sync)

            if n_ok > 0:
                st.success(
                    f"✅ {n_ok} barang berhasil diupdate! "
                    "Dashboard utama akan menampilkan EOQ & ROP terbaru."
                )
            if failed:
                st.error(f"Gagal update SKU: {', '.join(failed)}")
            st.rerun()


# ── Tab 2: Input manual forecast ─────────
with tab_manual:
    st.subheader("Input manual hasil forecast")
    st.caption(
        "Gunakan ini jika PPIC Forecasting System belum terhubung otomatis. "
        "Masukkan hasil prediksi per SKU secara manual."
    )

    engine = get_engine()
    if engine:
        try:
            df_sku = pd.read_sql(
                "SELECT sku, name FROM products WHERE is_active=TRUE ORDER BY name",
                engine
            )
            sku_opts = dict(zip(df_sku["name"] + " (" + df_sku["sku"] + ")", df_sku["sku"]))
        except Exception:
            sku_opts = {}
    else:
        sku_opts = {}

    with st.form("form_manual_forecast"):
        col1, col2 = st.columns(2)
        with col1:
            selected_item = st.selectbox(
                "Pilih barang",
                list(sku_opts.keys()) if sku_opts else ["(database belum terhubung)"]
            )
            n_bulan   = st.slider("Jumlah bulan forecast", 1, 12, 5)
            model_mape = st.number_input("MAPE model (%)", 0.0, 100.0, 25.0, step=0.1)
            window_size = st.number_input("Window size", 1, 24, 6)

        with col2:
            st.markdown("**Prediksi demand per bulan**")
            predictions = []
            for i in range(1, n_bulan + 1):
                val = st.number_input(
                    f"Bulan +{i}",
                    min_value=0.0, value=100.0, step=1.0,
                    key=f"pred_{i}"
                )
                predictions.append(val)

        submit_manual = st.form_submit_button("💾 Simpan Forecast", type="primary")

    if submit_manual and sku_opts:
        sku_val  = sku_opts[selected_item]
        name_val = selected_item.split(" (")[0]
        rows = [
            {
                "product_sku":    sku_val,
                "product_name":   name_val,
                "bulan_ke":       i + 1,
                "prediksi_demand": predictions[i],
                "model_mape":     model_mape,
                "window_size":    int(window_size),
            }
            for i in range(n_bulan)
        ]
        ok = save_forecast_to_db(rows)
        if ok:
            st.success(
                f"Forecast {n_bulan} bulan untuk **{name_val}** berhasil disimpan! "
                "Pergi ke tab **Sinkronisasi Otomatis** untuk mengupdate inventory."
            )
            st.rerun()


# ── Tab 3: Riwayat forecast ───────────────
with tab_history:
    st.subheader("Riwayat sesi forecast")
    df_hist = load_forecast_history()
    if df_hist.empty:
        st.info("Belum ada riwayat forecast.")
    else:
        df_hist["waktu"] = pd.to_datetime(df_hist["waktu"]).dt.strftime("%d/%m/%Y %H:%M")
        st.dataframe(
            df_hist.rename(columns={
                "sesi":               "Sesi",
                "product_sku":        "SKU",
                "product_name":       "Nama barang",
                "jumlah_periode":     "Periode",
                "rata_demand_bulanan":"Rata demand/bulan",
                "mape":               "MAPE (%)",
                "waktu":              "Waktu forecast",
            }),
            use_container_width=True,
            hide_index=True,
        )

        col_dl, _ = st.columns([1, 3])
        with col_dl:
            st.download_button(
                "⬇️ Download riwayat CSV",
                data=df_hist.to_csv(index=False).encode("utf-8"),
                file_name="riwayat_forecast.csv",
                mime="text/csv",
            )
