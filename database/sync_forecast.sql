-- ============================================================
-- sync_forecast.sql
-- Jalankan file ini di database inventory_db kamu:
--   psql -U postgres -d inventory_db -f database/sync_forecast.sql
-- ============================================================

-- Tabel penyimpanan hasil forecast dari PPIC Forecasting System
-- Jika sudah ada tabel ini di project PPIC kamu, skip bagian CREATE TABLE
-- dan sesuaikan nama tabelnya di view di bawah.
CREATE TABLE IF NOT EXISTS forecast_results (
    id              SERIAL PRIMARY KEY,
    forecast_date   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    product_sku     VARCHAR(50),        -- SKU barang, harus cocok dengan tabel products
    product_name    VARCHAR(150),       -- nama barang dari sistem PPIC
    bulan_ke        INT,                -- periode ke-1, ke-2, dst
    prediksi_demand NUMERIC(12,2),      -- hasil prediksi per bulan
    model_mape      NUMERIC(6,2),       -- MAPE model saat itu
    window_size     INT,
    created_by      VARCHAR(50) DEFAULT 'ppic_system'
);

-- Index supaya query cepat
CREATE INDEX IF NOT EXISTS idx_forecast_sku  ON forecast_results(product_sku);
CREATE INDEX IF NOT EXISTS idx_forecast_date ON forecast_results(forecast_date DESC);

-- ── View: ambil forecast terbaru per SKU ─────────────────────
-- Mengambil rata-rata prediksi demand dari forecast run paling baru
-- untuk setiap SKU, lalu dikonversi ke angka tahunan.
CREATE OR REPLACE VIEW v_demand_sync AS
WITH latest_run AS (
    -- Ambil forecast_date paling baru per SKU
    SELECT
        product_sku,
        MAX(forecast_date) AS latest_date
    FROM forecast_results
    GROUP BY product_sku
),
latest_forecast AS (
    -- Ambil semua baris dari run terbaru tersebut
    SELECT
        fr.product_sku,
        fr.product_name,
        fr.forecast_date,
        fr.prediksi_demand,
        fr.bulan_ke,
        fr.model_mape
    FROM forecast_results fr
    JOIN latest_run lr
        ON fr.product_sku  = lr.product_sku
        AND fr.forecast_date = lr.latest_date
)
SELECT
    p.id                                        AS product_id,
    p.sku,
    p.name                                      AS product_name,
    p.annual_demand                             AS annual_demand_lama,
    -- Rata-rata prediksi per bulan × 12 = estimasi tahunan
    ROUND(AVG(lf.prediksi_demand) * 12, 0)     AS annual_demand_baru,
    ROUND(AVG(lf.model_mape), 2)               AS mape,
    MAX(lf.forecast_date)                       AS forecast_date,
    COUNT(lf.bulan_ke)                          AS jumlah_periode,
    -- Selisih vs demand lama (untuk konfirmasi user)
    ROUND(
        (AVG(lf.prediksi_demand) * 12) - p.annual_demand
    , 0)                                        AS selisih_demand
FROM latest_forecast lf
JOIN products p ON p.sku = lf.product_sku
GROUP BY p.id, p.sku, p.name, p.annual_demand;
