# Cloud Task Tracker API (AWS Cloud Computing Project)

Aplikasi **Task & Project Tracker API** berbasis **FastAPI** yang di-deploy ke infrastruktur **AWS** menggunakan **Docker**, **Amazon EC2**, **Amazon RDS (PostgreSQL)**, dan **Amazon S3**.

## Arsitektur Sistem (*As-Built*)

```mermaid
flowchart LR
    User["User / Browser / Postman"] -->|"HTTP :8000"| IGW["Internet Gateway"]
    IGW --> PublicSub["Public Subnet (VPC)"]
    subgraph PublicSub
        EC2["EC2 t3.micro (Docker + FastAPI)"]
    end
    EC2 -->|"TCP :5432 (SG-to-SG)"| RDS["RDS PostgreSQL (Private Subnet)"]
    EC2 -->|"IAM Role (No Access Keys)"| S3["Private S3 Bucket (Attachments)"]
```

## Layanan AWS yang Digunakan
- **Amazon VPC**: Isolasi jaringan dengan Public Subnet (EC2) dan Private Subnets (RDS), serta Internet Gateway.
- **Amazon EC2 (`t3.micro`)**: Menjalankan container Docker FastAPI dengan restart policy (`--restart unless-stopped`) untuk pemulihan otomatis (*auto-recovery*).
- **Amazon RDS (`db.t3.micro` PostgreSQL)**: Database relasional terkelola di Private Subnet (`Publicly accessible: No`) untuk persistensi data.
- **Amazon S3 (Private Bucket)**: Penyimpanan lampiran tugas dengan akses melalui **IAM Role** pada EC2 dan **Presigned URL** (tanpa kredensial hardcoded).
- **AWS Security Groups & IAM**: Pembatasan akses jaringan (*least privilege*) — RDS hanya menerima koneksi dari Security Group EC2.

## Daftar Endpoint API
| Method | Endpoint | Deskripsi |
|---|---|---|
| `GET` | `/health` | Cek status API dan koneksi database |
| `POST` | `/tasks` | Membuat tugas baru |
| `GET` | `/tasks` | Mengambil daftar tugas (opsional filter `?status=pending\|in_progress\|done`) |
| `GET` | `/tasks/{task_id}` | Mengambil detail 1 tugas |
| `PUT` | `/tasks/{task_id}` | Mengubah judul, deskripsi, atau status tugas |
| `DELETE` | `/tasks/{task_id}` | Menghapus tugas |
| `POST` | `/tasks/{task_id}/attachment` | Mengunggah file lampiran ke S3 |
| `GET` | `/tasks/{task_id}/attachment` | Mendapatkan presigned URL sementara (5 menit) untuk lampiran |
| `GET` | `/docs` | Dokumentasi interaktif Swagger UI |

## Menjalankan Secara Lokal
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Atau menggunakan Docker Compose (termasuk PostgreSQL lokal):
```bash
docker compose up --build
```

## Langkah Deployment ke AWS
1. Buat **VPC** dengan Public & Private Subnets.
2. Buat **Security Groups**:
   - `ec2-api-sg`: Inbound `8000` (0.0.0.0/0) dan `22` (My IP).
   - `rds-db-sg`: Inbound `5432` hanya dari `ec2-api-sg`.
3. Buat **S3 Bucket** (Block all public access: ON).
4. Buat **IAM Role** untuk EC2 dengan izin akses ke S3 bucket tersebut.
5. Buat **RDS PostgreSQL** di Private Subnet dengan `rds-db-sg` dan `Publicly accessible: No`.
6. Luncurkan **EC2 (`t3.micro`)** di Public Subnet dengan `ec2-api-sg` dan IAM Role tersebut.
7. SSH ke EC2, install Docker, clone repository ini, buat file `.env`, lalu jalankan:
   ```bash
   docker build -t task-tracker .
   docker run -d --name task-api --restart unless-stopped -p 8000:8000 --env-file .env task-tracker
   ```

## Langkah Cleanup (Setelah Pengujian & Video Demo)
1. Terminate **EC2 Instance** (`task-tracker-ec2`).
2. Delete **RDS Instance** (lewati final snapshot jika tidak dibutuhkan lagi).
3. Kosongkan dan delete **S3 Bucket**.
4. Hapus **VPC** custom jika tidak dipakai lagi dan cek **Billing** untuk memastikan tidak ada resource aktif.
