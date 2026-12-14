# Tahap 01 — kompatibilitas request FS → AE

- Basis: kontrak ENDPOINT_INTERNAL_AI_UNTUK_AE.md, bagian 3.
- ChatRequest menerima history maksimal 8 pesan, role user/assistant. History opsional untuk kompatibilitas lama; batas defensif 8000 karakter per pesan perlu disepakati FS.
- confirmed_product_id maksimal 10 karakter.
- /chat dan /retrieve meneruskan history dan scope cabang ke ChatService. Tahap berikutnya mengonsumsi kedua parameter tersebut.
- Model, artifact dan main tidak diubah.
- Verifikasi: static review; pengujian runtime belum dijalankan. Tahap ini bukan release mandiri.
