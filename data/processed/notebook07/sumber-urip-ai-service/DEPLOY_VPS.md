# Deployment staging VPS Debian 13

## Preflight (read-only)
```bash
sudo ss -tulpn
systemctl list-units --type=service --state=running
docker system df
free -h
df -h /
vmstat 1 5
sudo nft list ruleset
```
Pastikan port 8000 loopback bebas, disk cukup, dan Docker daemon aktif. Jangan hentikan proses lain atau reset firewall. Jika port bentrok ubah AI_PORT dan upstream proxy. Jangan jalankan prune global. Alokasi awal 2 CPU, 2 GiB, 1 worker, log maksimum 3 x 10 MB; ukur setelah startup.

## Transfer dari komputer lokal
Download `sumber-urip-ai-service-v07.zip` dari Colab. Ganti USER dan VPS_HOST dengan nilai sendiri. Jangan kirim key lewat chat.
```bash
scp sumber-urip-ai-service-v07.zip USER@VPS_HOST:~/
ssh USER@VPS_HOST
```
Di VPS, gunakan direktori rilis baru supaya tidak menimpa aplikasi lain:
```bash
mkdir -p ~/sumber-urip-v07
cd ~/sumber-urip-v07
unzip ~/sumber-urip-ai-service-v07.zip
cd sumber-urip-ai-service
umask 077
cp -n .env.example .env
chmod 600 .env
python3 -c 'import secrets; print(secrets.token_hex(32))'
nano .env
```
Isi AI_SERVICE_KEY dengan nilai random tersebut secara privat, DATA_MODE=mock, AI_PORT=8000, ENABLE_DOCS=false. Isi GEMINI_API_KEY dan GEMINI_MODEL dari konfigurasi Colab bila diperlukan. Jangan commit .env. Pastikan key berbeda dari FS_API_KEY. Jangan menampilkan docker compose config tanpa --quiet karena dapat menampilkan secrets.
```bash
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
curl --fail http://127.0.0.1:8000/health
docker compose logs --tail=50 ai
docker stats --no-stream
df -h /
```
Docker build belum diverifikasi. Jika gagal dependency, catat error dan jangan upgrade sklearn sembarangan. Docker restart policy bukan auto-restart untuk status unhealthy saja.

## Smoke test lokal tanpa menaruh key di command history
```bash
python3 smoke_test.py http://127.0.0.1:8000
```
Masukkan service key pada prompt tersembunyi. Simpan output tanpa key untuk bukti. Test mock memastikan harga 46500, scope 403, auth 401. Jangan pakai mode backend sampai kontrak FS disepakati.

## HTTPS (hanya bila domain dan izin pengelolaan tersedia)
Pastikan DNS A (dan AAAA jika digunakan) menuju VPS dan 80/443 dapat diakses; jangan ubah firewall sebelum mengetahui aturan penyedia VPS dan akses SSH. Pastikan tidak ada reverse proxy lain. Jika tidak memiliki domain, gunakan SSH tunnel untuk pengujian pribadi (`ssh -L 8000:127.0.0.1:8000 USER@VPS_HOST` dari komputer lokal), bukan membuka port 8000. Untuk FS publik, sepakati domain atau tunnel terautentikasi dahulu.
```bash
sudo apt update
sudo apt install nginx certbot python3-certbot-nginx
```
Buat `/etc/nginx/sites-available/sumber-urip-ai` dengan editor sudo. Ganti AI_DOMAIN dengan hostname sebenarnya; jangan menjalankan konfigurasi placeholder.
```nginx
server {
    listen 80;
    server_name AI_DOMAIN;
    client_max_body_size 16k;
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_connect_timeout 5s;
        proxy_read_timeout 35s;
    }
}
```
```bash
sudo ln -s /etc/nginx/sites-available/sumber-urip-ai /etc/nginx/sites-enabled/sumber-urip-ai
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d AI_DOMAIN
sudo certbot renew --dry-run
```
Jangan mengirim API key lewat HTTP publik. Uji dari komputer luar VPS dengan `python3 smoke_test.py https://AI_DOMAIN` (salin script ke komputer lokal). Tambahkan rate limiting sesuai kapasitas dan kebijakan FS sebelum akses publik. Jangan mengekspos docs publik. Handoff URL HTTPS dan key melalui kanal aman; React tidak memegang key.

## Backend aktual & release gate
FS menyepakati API_CONTRACT.md, ID katalog sinkron, scope dan kategori pelanggan berasal dari server yang terautentikasi. Set DATA_MODE=backend, FS_API_BASE_URL=https://HOST_FS/internal/ai/ dan FS_API_KEY pada .env setelah kontrak diverifikasi. Jalankan `docker compose up -d` kembali. Uji harga/stok/diskon terhadap database FS, timeout, akses lintas cabang, dan tidak ada fallback CSV. Jangan menggunakan mock untuk transaksi. Evaluasi challenge yang gagal sebelum produksi. Pengujian ini tidak membuktikan keamanan lengkap. Jangan serahkan key kepada browser.

## Operasional & rollback
`docker compose ps`, `docker compose logs --tail=100 ai`, `docker stats --no-stream`, `df -h /`. Hentikan hanya project ini dengan `docker compose down` (tanpa -v). Pertahankan paket rilis lama dan konfigurasi secret privat untuk rollback. Tidak perlu menjalankan notebook atau Colab selama service aktif.
