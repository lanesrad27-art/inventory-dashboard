"""
inventory_calculations.py
Modul kalkulasi Inventory Control:
  - EOQ  (Economic Order Quantity)
  - ROP  (Reorder Point)
  - Safety Stock
  - ABC Classification
  - Inventory Turnover
"""

import math
import pandas as pd
import numpy as np


# ──────────────────────────────────────────
# 1. EOQ — Economic Order Quantity
# ──────────────────────────────────────────
def calculate_eoq(
    annual_demand: float,
    ordering_cost: float,
    unit_cost: float,
    holding_cost_pct: float,
) -> dict:
    """
    Hitung EOQ dengan rumus Wilson.

    Parameter:
        annual_demand    : kebutuhan per tahun (unit)
        ordering_cost    : biaya sekali pesan (Rp)
        unit_cost        : harga beli per unit (Rp)
        holding_cost_pct : % biaya simpan per tahun (mis: 20 → 20%)

    Return dict berisi:
        eoq              : jumlah pesan optimal
        holding_cost_per_unit : biaya simpan per unit per tahun
        total_annual_cost     : total biaya persediaan per tahun
        orders_per_year       : frekuensi pesan per tahun
        cycle_time_days       : selang waktu antar pesan (hari)
    """
    if annual_demand <= 0 or ordering_cost <= 0 or unit_cost <= 0:
        return {"error": "Semua nilai harus lebih dari 0"}

    H = unit_cost * (holding_cost_pct / 100)          # biaya simpan per unit/tahun
    eoq = math.sqrt((2 * annual_demand * ordering_cost) / H)

    orders_per_year   = annual_demand / eoq
    cycle_time_days   = 365 / orders_per_year
    total_order_cost  = orders_per_year * ordering_cost
    total_hold_cost   = (eoq / 2) * H
    total_annual_cost = total_order_cost + total_hold_cost

    return {
        "eoq":                    round(eoq),
        "holding_cost_per_unit":  round(H, 2),
        "orders_per_year":        round(orders_per_year, 1),
        "cycle_time_days":        round(cycle_time_days, 1),
        "total_order_cost":       round(total_order_cost),
        "total_holding_cost":     round(total_hold_cost),
        "total_annual_cost":      round(total_annual_cost),
    }


# ──────────────────────────────────────────
# 2. Safety Stock
# ──────────────────────────────────────────
def calculate_safety_stock(
    avg_daily_demand: float,
    max_daily_demand: float,
    avg_lead_time: float,
    max_lead_time: float,
) -> dict:
    """
    Hitung safety stock dengan metode max-max.

    Safety Stock = (max_demand × max_lead_time) - (avg_demand × avg_lead_time)
    """
    safety_stock = (max_daily_demand * max_lead_time) - (avg_daily_demand * avg_lead_time)
    safety_stock = max(0, round(safety_stock))

    return {
        "safety_stock":       safety_stock,
        "avg_daily_demand":   round(avg_daily_demand, 2),
        "max_daily_demand":   round(max_daily_demand, 2),
        "avg_lead_time_days": avg_lead_time,
        "max_lead_time_days": max_lead_time,
    }


# ──────────────────────────────────────────
# 3. ROP — Reorder Point
# ──────────────────────────────────────────
def calculate_rop(
    annual_demand: float,
    lead_time_days: float,
    safety_stock: float,
) -> dict:
    """
    Hitung ROP (titik pemesanan ulang).

    ROP = (D/365 × Lead Time) + Safety Stock
    """
    daily_demand = annual_demand / 365
    demand_during_lead_time = daily_demand * lead_time_days
    rop = demand_during_lead_time + safety_stock

    return {
        "rop":                       round(rop),
        "daily_demand":              round(daily_demand, 2),
        "demand_during_lead_time":   round(demand_during_lead_time),
        "safety_stock":              round(safety_stock),
        "lead_time_days":            lead_time_days,
    }


# ──────────────────────────────────────────
# 4. Status Stok
# ──────────────────────────────────────────
def get_stock_status(current_stock: float, rop: float, safety_stock: float) -> str:
    """Tentukan status stok: AMAN / REORDER / KRITIS."""
    if current_stock <= safety_stock:
        return "KRITIS"
    elif current_stock <= rop:
        return "REORDER"
    else:
        return "AMAN"


# ──────────────────────────────────────────
# 5. ABC Classification
# ──────────────────────────────────────────
def classify_abc(df: pd.DataFrame,
                 annual_usage_col: str = "annual_demand",
                 unit_cost_col: str = "unit_cost") -> pd.DataFrame:
    """
    Klasifikasi ABC berdasarkan nilai penggunaan tahunan.

    Kelas A : kumulatif 0–80%  nilai
    Kelas B : kumulatif 80–95% nilai
    Kelas C : kumulatif 95–100% nilai

    Parameter:
        df               : DataFrame produk
        annual_usage_col : kolom jumlah kebutuhan per tahun
        unit_cost_col    : kolom harga per unit

    Return DataFrame dengan kolom tambahan:
        annual_value, value_pct, cumulative_pct, abc_class
    """
    df = df.copy()
    df["annual_value"] = df[annual_usage_col] * df[unit_cost_col]
    df = df.sort_values("annual_value", ascending=False).reset_index(drop=True)

    total_value       = df["annual_value"].sum()
    df["value_pct"]   = df["annual_value"] / total_value * 100
    df["cumulative_pct"] = df["value_pct"].cumsum()

    def _classify(cum_pct):
        if cum_pct <= 80:
            return "A"
        elif cum_pct <= 95:
            return "B"
        else:
            return "C"

    df["abc_class"] = df["cumulative_pct"].apply(_classify)
    return df


# ──────────────────────────────────────────
# 6. Inventory Turnover & Days on Hand
# ──────────────────────────────────────────
def calculate_turnover(
    annual_demand: float,
    avg_stock: float,
    unit_cost: float,
) -> dict:
    """
    Hitung inventory turnover ratio dan days on hand.

    Turnover    = COGS / Rata-rata nilai stok
    Days on hand = 365 / Turnover
    """
    if avg_stock <= 0:
        return {"error": "Rata-rata stok harus > 0"}

    cogs     = annual_demand * unit_cost
    avg_inv  = avg_stock * unit_cost
    turnover = cogs / avg_inv
    doh      = 365 / turnover

    return {
        "turnover_ratio":   round(turnover, 2),
        "days_on_hand":     round(doh, 1),
        "cogs":             round(cogs),
        "avg_inventory_value": round(avg_inv),
    }


# ──────────────────────────────────────────
# 7. Batch hitung semua metrik (untuk DataFrame)
# ──────────────────────────────────────────
def calculate_all_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """
    Hitung EOQ, ROP, status, dan nilai stok untuk seluruh produk.

    Kolom yang dibutuhkan di df:
        sku, name, current_stock, safety_stock, annual_demand,
        unit_cost, ordering_cost, holding_cost_pct, lead_time_days
    """
    results = []
    for _, row in df.iterrows():
        eoq_result = calculate_eoq(
            row["annual_demand"],
            row["ordering_cost"],
            row["unit_cost"],
            row["holding_cost_pct"],
        )
        rop_result = calculate_rop(
            row["annual_demand"],
            row["lead_time_days"],
            row["safety_stock"],
        )
        status = get_stock_status(
            row["current_stock"],
            rop_result["rop"],
            row["safety_stock"],
        )

        results.append({
            **row.to_dict(),
            "eoq":          eoq_result.get("eoq", 0),
            "rop":          rop_result.get("rop", 0),
            "status":       status,
            "stock_value":  round(row["current_stock"] * row["unit_cost"]),
            "annual_value": round(row["annual_demand"] * row["unit_cost"]),
            "orders_per_year": eoq_result.get("orders_per_year", 0),
            "total_annual_cost": eoq_result.get("total_annual_cost", 0),
        })

    result_df = pd.DataFrame(results)
    return result_df


# ──────────────────────────────────────────
# Contoh penggunaan (jalankan file ini langsung)
# ──────────────────────────────────────────
if __name__ == "__main__":
    # --- Contoh single produk ---
    print("=" * 50)
    print("CONTOH: Plat Besi 3mm")
    print("=" * 50)

    eoq = calculate_eoq(
        annual_demand=1200,
        ordering_cost=75000,
        unit_cost=185000,
        holding_cost_pct=20,
    )
    print(f"EOQ          : {eoq['eoq']} lembar")
    print(f"Pesan/tahun  : {eoq['orders_per_year']}x")
    print(f"Selang waktu : {eoq['cycle_time_days']} hari")
    print(f"Total biaya  : Rp {eoq['total_annual_cost']:,.0f}")

    rop = calculate_rop(annual_demand=1200, lead_time_days=5, safety_stock=80)
    print(f"\nROP          : {rop['rop']} lembar")
    print(f"Daily demand : {rop['daily_demand']} lembar/hari")

    status = get_stock_status(current_stock=42, rop=rop["rop"], safety_stock=80)
    print(f"Status stok  : {status}")

    # --- Contoh ABC classification ---
    print("\n" + "=" * 50)
    print("KLASIFIKASI ABC — Sampel 5 Produk")
    print("=" * 50)

    sample = pd.DataFrame({
        "sku":           ["BM-001", "BM-002", "KP-001", "KP-002", "CN-001"],
        "name":          ["Plat Besi 3mm", "Baja Hollow", "Baut M8", "Mur M10", "Cat Primer"],
        "annual_demand": [1200, 800, 15000, 12000, 600],
        "unit_cost":     [185000, 95000, 850, 650, 35000],
    })

    classified = classify_abc(sample)
    print(classified[["sku", "name", "annual_value", "cumulative_pct", "abc_class"]].to_string(index=False))
