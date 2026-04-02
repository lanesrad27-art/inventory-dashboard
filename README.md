# 📦 Inventory Control Dashboard

Dashboard manajemen stok berbasis web untuk tim PPIC, dibangun dengan Python + Streamlit + PostgreSQL.

---

## Fitur Utama

- **KPI real-time** — total SKU, nilai stok, jumlah barang kritis & reorder
- **EOQ otomatis** — kalkulasi Economic Order Quantity per produk
- **ROP otomatis** — titik reorder berdasarkan lead time & safety stock
- **Klasifikasi ABC** — segmentasi barang berdasarkan nilai penggunaan
- **Grafik sawtooth** — visualisasi pola stok ideal
- **Alert pintar** — notifikasi barang yang perlu tindakan segera
- **Input transaksi** — catat barang masuk & keluar
- **Export CSV** — unduh laporan stok

---

## Struktur Folder

```
inventory_dashboard/
├── app.py                      # Aplikasi utama Streamlit
├── database.py                 # Koneksi & query PostgreSQL
├── inventory_calculations.py   # Modul EOQ, ROP, ABC
├── requirements.txt
├── .streamlit/
│   └── secrets.toml            # Credential DB (jangan di-commit!)
└── database/
    └── schema.sql              # DDL + sample data PostgreSQL
```

---

## Setup & Menjalankan

### 1. Clone / download project ini

```bash
git clone https://github.com/username/inventory-dashboard.git
cd inventory-dashboard
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Setup PostgreSQL

Pastikan PostgreSQL sudah terinstall, lalu jalankan schema:

```bash
psql -U postgres -c "CREATE DATABASE inventory_db;"
psql -U postgres -d inventory_db -f database/schema.sql
```

### 4. Konfigurasi koneksi database

Edit file `.streamlit/secrets.toml`:

```toml
[database]
host     = "localhost"
port     = 5432
dbname   = "inventory_db"
user     = "postgres"
password = "password_kamu"
```

### 5. Jalankan aplikasi

```bash
streamlit run app.py
```

Buka browser di: **http://localhost:8501**

---

## Deploy ke Streamlit Cloud (GRATIS)

1. Push project ke GitHub (pastikan `secrets.toml` ada di `.gitignore`!)
2. Buka [share.streamlit.io](https://share.streamlit.io)
3. Connect repository GitHub kamu
4. Set `app.py` sebagai main file
5. Di bagian **Secrets**, isi credential database
6. Klik **Deploy** — selesai!

---

## Rumus yang Digunakan

### EOQ (Economic Order Quantity)
```
EOQ = √(2DS / H)

D = kebutuhan per tahun
S = biaya sekali pesan
H = biaya simpan per unit per tahun (unit_cost × holding_cost%)
```

### ROP (Reorder Point)
```
ROP = (D/365 × Lead Time) + Safety Stock
```

### Safety Stock (metode max-max)
```
SS = (Demand maks × Lead time maks) - (Demand rata-rata × Lead time rata-rata)
```

### Klasifikasi ABC
```
Kelas A → 20% item, 80% nilai penggunaan tahunan  → prioritas tinggi
Kelas B → 30% item, 15% nilai                     → prioritas sedang
Kelas C → 50% item, 5% nilai                      → prioritas rendah
```

---

## Pengembangan Lanjutan (Ideas)

- [ ] Integrasi dengan PPIC Forecasting System (prediksi `annual_demand` otomatis)
- [ ] Notifikasi email/WhatsApp saat stok kritis
- [ ] Multi-user login dengan role (Admin / Viewer)
- [ ] Analisis supplier performance
- [ ] Laporan bulanan otomatis PDF

---

## Tech Stack

| Layer       | Teknologi           |
|-------------|---------------------|
| Frontend    | Streamlit           |
| Backend     | Python 3.10+        |
| Database    | PostgreSQL          |
| ORM         | SQLAlchemy          |
| Visualisasi | Plotly Express      |
| Data        | Pandas, NumPy       |

---

*Project ini merupakan bagian dari portofolio PPIC Digital System.*
