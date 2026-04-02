"""
database.py
Koneksi dan query ke PostgreSQL menggunakan SQLAlchemy + pandas.
"""

import os
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import streamlit as st


# ──────────────────────────────────────────
# Koneksi
# ──────────────────────────────────────────
@st.cache_resource
def get_engine():
    try:
        db = st.secrets["database"]
        # Support both url format and host/user/password format
        if "url" in db:
            url = db["url"]
        else:
            url = (
                f"postgresql://{db['user']}:{db['password']}"
                f"@{db['host']}:{db['port']}/{db['dbname']}"
            )
        engine = create_engine(url, pool_pre_ping=True)
        return engine
    except Exception as e:
        st.error(f"Gagal konek ke database: {e}")
        return None


# ──────────────────────────────────────────
# Query helpers
# ──────────────────────────────────────────
@st.cache_data(ttl=60)
def load_stock_status() -> pd.DataFrame:
    """Ambil semua data stok + EOQ + ROP dari view v_stock_status."""
    engine = get_engine()
    if engine is None:
        return pd.DataFrame()
    query = "SELECT * FROM v_stock_status ORDER BY abc_class, name"
    return pd.read_sql(query, engine)


@st.cache_data(ttl=60)
def load_transactions(days: int = 90) -> pd.DataFrame:
    """Ambil histori transaksi N hari terakhir."""
    engine = get_engine()
    if engine is None:
        return pd.DataFrame()
    query = f"""
        SELECT
            st.id,
            p.sku,
            p.name AS product_name,
            st.transaction_type,
            st.quantity,
            st.unit_price,
            st.reference_no,
            st.notes,
            st.transaction_date
        FROM stock_transactions st
        JOIN products p ON st.product_id = p.id
        WHERE st.transaction_date >= CURRENT_DATE - INTERVAL '{days} days'
        ORDER BY st.transaction_date DESC, st.id DESC
    """
    return pd.read_sql(query, engine)


@st.cache_data(ttl=60)
def load_categories() -> pd.DataFrame:
    engine = get_engine()
    if engine is None:
        return pd.DataFrame()
    return pd.read_sql("SELECT id, name FROM categories ORDER BY name", engine)


@st.cache_data(ttl=60)
def load_suppliers() -> pd.DataFrame:
    engine = get_engine()
    if engine is None:
        return pd.DataFrame()
    return pd.read_sql("SELECT id, name, lead_time_days FROM suppliers ORDER BY name", engine)


def add_transaction(product_id: int, txn_type: str, quantity: float,
                    unit_price: float, reference_no: str, notes: str) -> bool:
    """Tambah transaksi baru (IN / OUT)."""
    engine = get_engine()
    if engine is None:
        return False
    try:
        with engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO stock_transactions
                    (product_id, transaction_type, quantity, unit_price, reference_no, notes)
                VALUES (:pid, :ttype, :qty, :price, :ref, :notes)
            """), {"pid": product_id, "ttype": txn_type, "qty": quantity,
                   "price": unit_price, "ref": reference_no, "notes": notes})

            # Update current_stock di tabel products
            delta = quantity if txn_type == "IN" else -quantity
            conn.execute(text("""
                UPDATE products
                SET current_stock = current_stock + :delta,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = :pid
            """), {"delta": delta, "pid": product_id})

        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Gagal menyimpan transaksi: {e}")
        return False


def update_product_demand(product_id: int, annual_demand: float) -> bool:
    """Update estimasi kebutuhan tahunan produk."""
    engine = get_engine()
    if engine is None:
        return False
    try:
        with engine.begin() as conn:
            conn.execute(text("""
                UPDATE products
                SET annual_demand = :demand, updated_at = CURRENT_TIMESTAMP
                WHERE id = :pid
            """), {"demand": annual_demand, "pid": product_id})
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Gagal update demand: {e}")
        return False
