-- ============================================================
-- INVENTORY CONTROL DASHBOARD - Database Schema
-- PostgreSQL
-- ============================================================

-- Tabel kategori barang
CREATE TABLE IF NOT EXISTS categories (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    description TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabel supplier
CREATE TABLE IF NOT EXISTS suppliers (
    id           SERIAL PRIMARY KEY,
    name         VARCHAR(150) NOT NULL,
    contact      VARCHAR(100),
    phone        VARCHAR(20),
    email        VARCHAR(100),
    lead_time_days INT DEFAULT 7,       -- rata-rata lead time pengiriman (hari)
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabel produk / barang
CREATE TABLE IF NOT EXISTS products (
    id              SERIAL PRIMARY KEY,
    sku             VARCHAR(50) UNIQUE NOT NULL,
    name            VARCHAR(150) NOT NULL,
    category_id     INT REFERENCES categories(id),
    supplier_id     INT REFERENCES suppliers(id),
    unit            VARCHAR(20) DEFAULT 'pcs',
    current_stock   NUMERIC(12,2) DEFAULT 0,
    safety_stock    NUMERIC(12,2) DEFAULT 0,   -- stok minimum (buffer)
    unit_cost       NUMERIC(15,2) DEFAULT 0,   -- harga beli per unit
    holding_cost_pct NUMERIC(5,2) DEFAULT 20,  -- % biaya simpan per tahun
    ordering_cost   NUMERIC(12,2) DEFAULT 50000, -- biaya sekali pesan (Rp)
    annual_demand   NUMERIC(12,2) DEFAULT 0,   -- estimasi kebutuhan per tahun
    abc_class       CHAR(1) DEFAULT 'C',       -- A, B, atau C
    is_active       BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabel transaksi stok (masuk & keluar)
CREATE TABLE IF NOT EXISTS stock_transactions (
    id              SERIAL PRIMARY KEY,
    product_id      INT REFERENCES products(id),
    transaction_type VARCHAR(10) NOT NULL CHECK (transaction_type IN ('IN', 'OUT')),
    quantity        NUMERIC(12,2) NOT NULL,
    unit_price      NUMERIC(15,2),
    reference_no    VARCHAR(100),          -- nomor PO / DO / SO
    notes           TEXT,
    transaction_date DATE DEFAULT CURRENT_DATE,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabel purchase orders (opsional, untuk fitur lanjutan)
CREATE TABLE IF NOT EXISTS purchase_orders (
    id              SERIAL PRIMARY KEY,
    po_number       VARCHAR(50) UNIQUE NOT NULL,
    product_id      INT REFERENCES products(id),
    supplier_id     INT REFERENCES suppliers(id),
    quantity        NUMERIC(12,2) NOT NULL,
    unit_price      NUMERIC(15,2),
    status          VARCHAR(20) DEFAULT 'pending'
                    CHECK (status IN ('pending','confirmed','received','cancelled')),
    order_date      DATE DEFAULT CURRENT_DATE,
    expected_date   DATE,
    received_date   DATE,
    notes           TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- SAMPLE DATA
-- ============================================================

INSERT INTO categories (name, description) VALUES
    ('Bahan Baku', 'Material mentah untuk produksi'),
    ('Komponen', 'Komponen rakitan setengah jadi'),
    ('Consumable', 'Bahan habis pakai'),
    ('Spare Part', 'Suku cadang mesin')
ON CONFLICT DO NOTHING;

INSERT INTO suppliers (name, contact, phone, email, lead_time_days) VALUES
    ('PT Baja Utama', 'Budi Santoso', '021-5551234', 'budi@bajautama.com', 5),
    ('CV Maju Jaya', 'Siti Rahayu', '021-5559876', 'siti@majujaya.com', 7),
    ('UD Teknik Makmur', 'Agus Prayitno', '0812-3456789', 'agus@teknikmakmur.com', 3)
ON CONFLICT DO NOTHING;

INSERT INTO products (sku, name, category_id, supplier_id, unit, current_stock,
    safety_stock, unit_cost, holding_cost_pct, ordering_cost, annual_demand, abc_class)
VALUES
    ('BM-001', 'Plat Besi 3mm', 1, 1, 'lembar', 42, 80, 185000, 20, 75000, 1200, 'A'),
    ('BM-002', 'Baja Hollow 40x40', 1, 1, 'batang', 125, 50, 95000, 20, 75000, 800, 'A'),
    ('KP-001', 'Baut M8 x 25', 2, 2, 'pcs', 1250, 500, 850, 25, 25000, 15000, 'C'),
    ('KP-002', 'Mur Hex M10', 2, 2, 'pcs', 180, 250, 650, 25, 25000, 12000, 'C'),
    ('KP-003', 'Seal Karet 10mm', 2, 3, 'pcs', 680, 200, 4500, 20, 35000, 5000, 'B'),
    ('CN-001', 'Cat Primer Abu-abu', 3, 3, 'kg', 95, 100, 35000, 30, 50000, 600, 'B'),
    ('CN-002', 'Elektroda Las 3.2mm', 3, 2, 'kg', 380, 150, 28000, 25, 40000, 2400, 'B'),
    ('SP-001', 'V-Belt A-48', 4, 3, 'pcs', 15, 10, 125000, 20, 50000, 120, 'A'),
    ('SP-002', 'Bearing 6205', 4, 1, 'pcs', 28, 15, 85000, 20, 50000, 180, 'A'),
    ('BM-003', 'Pipa Galvanis 1 inch', 1, 1, 'batang', 67, 30, 145000, 20, 75000, 500, 'B')
ON CONFLICT (sku) DO NOTHING;

-- Sample transaksi
INSERT INTO stock_transactions (product_id, transaction_type, quantity, unit_price, reference_no, transaction_date)
VALUES
    (1, 'IN',  200, 185000, 'PO-2024-001', CURRENT_DATE - 30),
    (1, 'OUT', 80,  185000, 'SO-2024-010', CURRENT_DATE - 25),
    (1, 'OUT', 60,  185000, 'SO-2024-015', CURRENT_DATE - 15),
    (1, 'OUT', 18,  185000, 'SO-2024-020', CURRENT_DATE - 5),
    (3, 'IN',  5000, 850,  'PO-2024-002', CURRENT_DATE - 20),
    (3, 'OUT', 2000, 850,  'SO-2024-011', CURRENT_DATE - 18),
    (3, 'OUT', 1750, 850,  'SO-2024-016', CURRENT_DATE - 8),
    (6, 'IN',  200, 35000, 'PO-2024-003', CURRENT_DATE - 45),
    (6, 'OUT', 60,  35000, 'SO-2024-008', CURRENT_DATE - 30),
    (6, 'OUT', 45,  35000, 'SO-2024-018', CURRENT_DATE - 10);

-- View: status stok lengkap dengan EOQ & ROP
CREATE OR REPLACE VIEW v_stock_status AS
SELECT
    p.id,
    p.sku,
    p.name,
    c.name AS category,
    s.name AS supplier,
    p.unit,
    p.current_stock,
    p.safety_stock,
    p.annual_demand,
    p.unit_cost,
    p.ordering_cost,
    p.holding_cost_pct,
    s.lead_time_days,
    p.abc_class,
    -- EOQ = sqrt(2 * D * S / H)
    ROUND(
        SQRT(2.0 * p.annual_demand * p.ordering_cost
            / (p.unit_cost * p.holding_cost_pct / 100.0))
    , 0) AS eoq,
    -- ROP = (D/365 * lead_time) + safety_stock
    ROUND(
        (p.annual_demand / 365.0 * s.lead_time_days) + p.safety_stock
    , 0) AS rop,
    -- Nilai stok
    ROUND(p.current_stock * p.unit_cost, 0) AS stock_value,
    -- Status
    CASE
        WHEN p.current_stock <= p.safety_stock THEN 'KRITIS'
        WHEN p.current_stock <= ROUND((p.annual_demand/365.0 * s.lead_time_days) + p.safety_stock, 0)
            THEN 'REORDER'
        ELSE 'AMAN'
    END AS status
FROM products p
LEFT JOIN categories c ON p.category_id = c.id
LEFT JOIN suppliers s  ON p.supplier_id = s.id
WHERE p.is_active = TRUE;
