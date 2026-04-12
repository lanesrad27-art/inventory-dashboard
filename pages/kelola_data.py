"""
pages/kelola_data.py
Halaman kelola data inventory — tambah, edit, nonaktifkan barang.
Letakkan file ini di folder pages/ agar muncul sebagai halaman baru di Streamlit.
"""

import streamlit as st
import pandas as pd
from sqlalchemy import text
from database import get_engine, load_stock_status

st.set_page_config(page_title="Kelola Data Barang", page_icon="⚙️", layout="wide")

# ── Proteksi login ──
if not st.session_state.get("logged_in", False):
    st.error("🔒 Halaman ini membutuhkan login.")
    st.page_link("app.py", label="Kembali ke halaman login", icon="🏠")
    st.stop()

# ── Cek role ──
_user     = st.session_state.get("user", {})
_is_admin = _user.get("role") == "admin"

# ══════════════════════════════════════════════════════════════════
#  SOLUSI A — st.data_editor: update angka langsung di tabel
#  Gunakan ini di halaman manapun untuk edit kolom numerik cepat.
# ══════════════════════════════════════════════════════════════════

def save_edited_rows(original_df: pd.DataFrame, edited_df: pd.DataFrame) -> int:
    """
    Bandingkan original vs edited DataFrame dari st.data_editor,
    lalu UPDATE hanya baris yang benar-benar berubah ke PostgreSQL.

    Kolom yang bisa diedit: current_stock, safety_stock, annual_demand,
                             unit_cost, ordering_cost, holding_cost_pct.

    Return: jumlah baris yang berhasil diupdate.
    """
    engine = get_engine()
    if engine is None:
        st.error("Tidak bisa konek ke database.")
        return 0

    # Kolom yang boleh diupdate via data_editor
    editable_cols = [
        "current_stock", "safety_stock", "annual_demand",
        "unit_cost", "ordering_cost", "holding_cost_pct",
    ]
    # Filter hanya kolom yang ada di kedua df
    editable_cols = [c for c in editable_cols
                     if c in original_df.columns and c in edited_df.columns]

    updated = 0
    with engine.begin() as conn:
        for idx in original_df.index:
            row_orig = original_df.loc[idx]
            row_edit = edited_df.loc[idx]

            # Cari kolom yang berubah untuk baris ini
            changed = {
                col: row_edit[col]
                for col in editable_cols
                if row_orig[col] != row_edit[col]
            }

            if not changed:
                continue  # Tidak ada perubahan, skip

            # Bangun SET clause dinamis
            set_clause = ", ".join(f"{col} = :{col}" for col in changed)
            params = {**changed, "id": int(row_orig["id"])}

            conn.execute(text(f"""
                UPDATE products
                SET {set_clause}, updated_at = CURRENT_TIMESTAMP
                WHERE id = :id
            """), params)
            updated += 1

    if updated > 0:
        st.cache_data.clear()
    return updated


# ══════════════════════════════════════════════════════════════════
#  SOLUSI B — Halaman CRUD Lengkap
#  Edit semua field, tambah barang baru, nonaktifkan barang.
# ══════════════════════════════════════════════════════════════════

def load_full_products() -> pd.DataFrame:
    """Ambil semua produk aktif beserta nama kategori & supplier."""
    engine = get_engine()
    if engine is None:
        return pd.DataFrame()
    query = """
        SELECT
            p.id, p.sku, p.name, p.unit,
            c.name  AS category,  p.category_id,
            s.name  AS supplier,  p.supplier_id,
            p.current_stock, p.safety_stock,
            p.unit_cost, p.ordering_cost, p.holding_cost_pct,
            p.annual_demand, p.abc_class, p.is_active
        FROM products p
        LEFT JOIN categories c ON p.category_id = c.id
        LEFT JOIN suppliers  s ON p.supplier_id  = s.id
        ORDER BY p.name
    """
    return pd.read_sql(query, engine)


def load_category_options() -> dict:
    engine = get_engine()
    if engine is None:
        return {}
    df = pd.read_sql("SELECT id, name FROM categories ORDER BY name", engine)
    return dict(zip(df["name"], df["id"]))


def load_supplier_options() -> dict:
    engine = get_engine()
    if engine is None:
        return {}
    df = pd.read_sql("SELECT id, name FROM suppliers ORDER BY name", engine)
    return dict(zip(df["name"], df["id"]))


def update_product(product_id: int, data: dict) -> bool:
    """Update satu produk berdasarkan dict {kolom: nilai}."""
    engine = get_engine()
    if engine is None:
        return False
    try:
        set_clause = ", ".join(f"{k} = :{k}" for k in data)
        with engine.begin() as conn:
            conn.execute(text(f"""
                UPDATE products
                SET {set_clause}, updated_at = CURRENT_TIMESTAMP
                WHERE id = :id
            """), {**data, "id": product_id})
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Gagal update: {e}")
        return False


def insert_product(data: dict) -> bool:
    """Tambah produk baru ke tabel products."""
    engine = get_engine()
    if engine is None:
        return False
    try:
        cols   = ", ".join(data.keys())
        vals   = ", ".join(f":{k}" for k in data.keys())
        with engine.begin() as conn:
            conn.execute(text(f"""
                INSERT INTO products ({cols}) VALUES ({vals})
            """), data)
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Gagal tambah barang: {e}")
        return False


def deactivate_product(product_id: int) -> bool:
    """Nonaktifkan barang (soft delete — tidak dihapus dari DB)."""
    engine = get_engine()
    if engine is None:
        return False
    try:
        with engine.begin() as conn:
            conn.execute(text("""
                UPDATE products SET is_active = FALSE WHERE id = :id
            """), {"id": product_id})
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Gagal nonaktifkan: {e}")
        return False


# ──────────────────────────────────────────
# UI — Render halaman
# ──────────────────────────────────────────
st.title("⚙️ Kelola Data Barang")
st.caption("Edit nama, angka, kategori, supplier — semua bisa diubah langsung dari sini.")

if not _is_admin:
    st.warning("⚠️ Hanya Admin yang bisa mengedit data barang. Kamu login sebagai **Viewer**.")
    st.stop()

tab_edit, tab_angka, tab_tambah = st.tabs([
    "✏️ Edit Data Lengkap",
    "🔢 Update Angka Cepat",
    "➕ Tambah Barang Baru",
])


# ── Tab 1: Edit data lengkap per barang ──
with tab_edit:
    st.subheader("Pilih barang yang ingin diedit")
    df_prod = load_full_products()

    if df_prod.empty:
        st.info("Belum ada data atau database belum terhubung.")
    else:
        cat_opts = load_category_options()
        sup_opts = load_supplier_options()

        # Pilih barang via selectbox
        product_names = df_prod["name"] + " (" + df_prod["sku"] + ")"
        selected_name = st.selectbox("Pilih barang", product_names)
        selected_idx  = product_names[product_names == selected_name].index[0]
        row = df_prod.loc[selected_idx]

        st.divider()
        with st.form("form_edit_barang"):
            col1, col2 = st.columns(2)

            with col1:
                st.markdown("**Informasi dasar**")
                new_sku  = st.text_input("SKU", value=row["sku"])
                new_name = st.text_input("Nama barang", value=row["name"])
                new_unit = st.text_input("Satuan", value=row["unit"])
                new_cat  = st.selectbox(
                    "Kategori",
                    list(cat_opts.keys()),
                    index=list(cat_opts.keys()).index(row["category"])
                    if row["category"] in cat_opts else 0,
                )
                new_sup  = st.selectbox(
                    "Supplier",
                    list(sup_opts.keys()),
                    index=list(sup_opts.keys()).index(row["supplier"])
                    if row["supplier"] in sup_opts else 0,
                )
                new_abc  = st.selectbox(
                    "Kelas ABC",
                    ["A", "B", "C"],
                    index=["A","B","C"].index(row["abc_class"])
                    if row["abc_class"] in ["A","B","C"] else 2,
                )

            with col2:
                st.markdown("**Data stok & biaya**")
                new_stock   = st.number_input("Stok saat ini",
                    value=float(row["current_stock"]), min_value=0.0, step=1.0)
                new_safety  = st.number_input("Safety stock",
                    value=float(row["safety_stock"]), min_value=0.0, step=1.0)
                new_demand  = st.number_input("Kebutuhan per tahun",
                    value=float(row["annual_demand"]), min_value=0.0, step=1.0)
                new_cost    = st.number_input("Harga beli/unit (Rp)",
                    value=float(row["unit_cost"]), min_value=0.0, step=1000.0)
                new_order_c = st.number_input("Biaya pesan (Rp)",
                    value=float(row["ordering_cost"]), min_value=0.0, step=1000.0)
                new_hold_pct = st.slider("Biaya simpan (%/tahun)",
                    5, 50, int(row["holding_cost_pct"]))

            col_save, col_del = st.columns([3, 1])
            with col_save:
                submitted = st.form_submit_button("💾 Simpan Perubahan", type="primary",
                                                  use_container_width=True)
            with col_del:
                delete_btn = st.form_submit_button("🗑️ Nonaktifkan", type="secondary",
                                                   use_container_width=True)

        if submitted:
            ok = update_product(int(row["id"]), {
                "sku":              new_sku,
                "name":             new_name,
                "unit":             new_unit,
                "category_id":      cat_opts[new_cat],
                "supplier_id":      sup_opts[new_sup],
                "abc_class":        new_abc,
                "current_stock":    new_stock,
                "safety_stock":     new_safety,
                "annual_demand":    new_demand,
                "unit_cost":        new_cost,
                "ordering_cost":    new_order_c,
                "holding_cost_pct": new_hold_pct,
            })
            if ok:
                st.success(f"Data **{new_name}** berhasil diupdate!")
                st.rerun()

        if delete_btn:
            ok = deactivate_product(int(row["id"]))
            if ok:
                st.warning(f"Barang **{row['name']}** dinonaktifkan.")
                st.rerun()


# ── Tab 2: Update angka cepat via data_editor (Solusi A) ──
with tab_angka:
    st.subheader("Edit angka langsung di tabel")
    st.caption("Klik sel untuk mengedit. Tekan Enter atau klik di luar sel, lalu klik Simpan.")

    df_prod2 = load_full_products()
    if df_prod2.empty:
        st.info("Belum ada data.")
    else:
        editable_cols = [
            "current_stock", "safety_stock", "annual_demand",
            "unit_cost", "ordering_cost", "holding_cost_pct",
        ]
        display_cols  = ["sku", "name", "unit"] + editable_cols

        # Simpan snapshot original di session state
        if "original_df" not in st.session_state:
            st.session_state.original_df = df_prod2[["id"] + display_cols].copy()

        edited_df = st.data_editor(
            st.session_state.original_df[display_cols],
            use_container_width=True,
            num_rows="fixed",
            column_config={
                "sku":              st.column_config.TextColumn("SKU", disabled=True),
                "name":             st.column_config.TextColumn("Nama", disabled=True),
                "unit":             st.column_config.TextColumn("Satuan", disabled=True),
                "current_stock":    st.column_config.NumberColumn("Stok saat ini", min_value=0),
                "safety_stock":     st.column_config.NumberColumn("Safety stock", min_value=0),
                "annual_demand":    st.column_config.NumberColumn("Kebutuhan/tahun", min_value=0),
                "unit_cost":        st.column_config.NumberColumn("Harga/unit (Rp)", min_value=0),
                "ordering_cost":    st.column_config.NumberColumn("Biaya pesan (Rp)", min_value=0),
                "holding_cost_pct": st.column_config.NumberColumn("Biaya simpan (%)", min_value=0, max_value=100),
            },
            key="data_editor_main",
        )

        col_btn, col_info = st.columns([1, 3])
        with col_btn:
            if st.button("💾 Simpan semua perubahan", type="primary", use_container_width=True):
                # Gabungkan edited dengan kolom id dari original
                edited_with_id = st.session_state.original_df[["id"]].copy()
                edited_with_id = edited_with_id.join(edited_df)

                orig_with_id = st.session_state.original_df.copy()

                n_updated = save_edited_rows(orig_with_id, edited_with_id)
                if n_updated > 0:
                    st.success(f"{n_updated} baris berhasil diupdate ke database!")
                    # Reset snapshot
                    st.session_state.original_df = load_full_products()[["id"] + display_cols].copy()
                    st.rerun()
                else:
                    st.info("Tidak ada perubahan yang terdeteksi.")

        with col_info:
            st.caption("Kolom SKU dan Nama tidak bisa diubah di sini. "
                       "Gunakan tab **Edit Data Lengkap** untuk mengubah nama barang.")


# ── Tab 3: Tambah barang baru ──
with tab_tambah:
    st.subheader("Tambah barang baru")
    cat_opts2 = load_category_options()
    sup_opts2 = load_supplier_options()

    with st.form("form_tambah_barang"):
        col1, col2 = st.columns(2)
        with col1:
            t_sku    = st.text_input("SKU *", placeholder="BM-011")
            t_name   = st.text_input("Nama barang *", placeholder="Plat Aluminium 2mm")
            t_unit   = st.text_input("Satuan", value="pcs")
            t_cat    = st.selectbox("Kategori", list(cat_opts2.keys()))
            t_sup    = st.selectbox("Supplier", list(sup_opts2.keys()))
            t_abc    = st.selectbox("Kelas ABC", ["A", "B", "C"], index=2)
        with col2:
            t_stock   = st.number_input("Stok awal", min_value=0.0, value=0.0, step=1.0)
            t_safety  = st.number_input("Safety stock", min_value=0.0, value=0.0, step=1.0)
            t_demand  = st.number_input("Kebutuhan/tahun", min_value=0.0, value=100.0, step=1.0)
            t_cost    = st.number_input("Harga beli/unit (Rp)", min_value=0.0, value=10000.0, step=1000.0)
            t_order_c = st.number_input("Biaya pesan (Rp)", min_value=0.0, value=50000.0, step=1000.0)
            t_hold    = st.slider("Biaya simpan (%/tahun)", 5, 50, 20)

        add_btn = st.form_submit_button("➕ Tambah Barang", type="primary")

    if add_btn:
        if not t_sku or not t_name:
            st.error("SKU dan Nama barang wajib diisi!")
        else:
            ok = insert_product({
                "sku":              t_sku,
                "name":             t_name,
                "unit":             t_unit,
                "category_id":      cat_opts2.get(t_cat),
                "supplier_id":      sup_opts2.get(t_sup),
                "abc_class":        t_abc,
                "current_stock":    t_stock,
                "safety_stock":     t_safety,
                "annual_demand":    t_demand,
                "unit_cost":        t_cost,
                "ordering_cost":    t_order_c,
                "holding_cost_pct": t_hold,
                "is_active":        True,
            })
            if ok:
                st.success(f"Barang **{t_name}** ({t_sku}) berhasil ditambahkan!")
                st.rerun()
