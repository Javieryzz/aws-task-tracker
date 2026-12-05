# Bukti Pengujian (Testing Evidence)

Pengujian dilakukan langsung terhadap aplikasi yang sudah di-deploy di **Amazon EC2 (`ap-southeast-2`)**, terhubung ke **Amazon RDS PostgreSQL** (Private Subnet) dan **Amazon S3** (Private Bucket via IAM Role).

- **API Base URL:** `http://16.176.8.125:8000`
- **Swagger UI:** `http://16.176.8.125:8000/docs`

---

## 1. Uji Fungsionalitas (API CRUD + S3 Attachment)

### `GET /health`
```json
{"status":"ok","database":"connected","s3_configured":true,"host":"5f4f1e63dc29","timestamp":"2026-12-05T05:58:56.831527+00:00"}
```

### `POST /tasks`
```json
{"id":1,"title":"Tugas Cloud Computing","description":"Uji CRUD + RDS + S3","status":"in_progress","attachment_key":null,"created_at":"2026-12-05T05:58:57.241814Z","updated_at":"2026-12-05T05:58:57.241819Z"}
```

### `PUT /tasks/1` (Update status ke `done`)
```json
{"id":1,"title":"Tugas Cloud Computing","description":"Uji CRUD + RDS + S3","status":"done","attachment_key":null,"created_at":"2026-12-05T05:58:57.241814Z","updated_at":"2026-12-05T05:58:57.683102Z"}
```

### `POST /tasks/1/attachment` (Upload file ke Private S3 Bucket)
```json
{"id":1,"title":"Tugas Cloud Computing","description":"Uji CRUD + RDS + S3","status":"done","attachment_key":"tasks/1/sample-evidence.txt","created_at":"2026-12-05T05:58:57.241814Z","updated_at":"2026-12-05T05:58:58.229451Z"}
```

### `GET /tasks/1/attachment` (Generate Presigned URL & Download)
- Endpoint mengembalikan `attachment_key: "tasks/1/sample-evidence.txt"` dan `presigned_url` sementara (berlaku 5 menit).
- Pengunduhan melalui `presigned_url` berhasil mengembalikan isi file: `AWS S3 Attachment Persistence Test File`.

---

## 2. Uji Persistensi Data (*Persistence Test*)
- **Skenario:** Setelah `task` dengan `id: 1` tersimpan di RDS dan file tersimpan di S3, container Docker di EC2 di-restart (`sudo docker restart task-api`).
- **Hasil (`GET /tasks/1` setelah restart):**
```json
{"id":1,"title":"Tugas Cloud Computing","description":"Uji CRUD + RDS + S3","status":"done","attachment_key":"tasks/1/sample-evidence.txt","created_at":"2026-12-05T05:58:57.241814Z","updated_at":"2026-12-05T05:58:58.229451Z"}
```
- **Kesimpulan:** Data tetap utuh karena disimpan di **Amazon RDS PostgreSQL** dan **Amazon S3**, bukan di memory/storage container EC2.

---

## 3. Uji Keamanan (*Security Test*)
1. **Isolasi Database (Private Subnet + Security Group Chaining):**
   - Uji koneksi TCP dari internet publik ke endpoint RDS port `5432`:
     `Test-NetConnection -ComputerName task-tracker-db.cr8c40o6yc2n.ap-southeast-2.rds.amazonaws.com -Port 5432`
   - **Hasil:** `TcpTestSucceeded : False` (RDS memiliki `Publicly accessible: No` dan `rds-db-sg` hanya menerima trafik dari `ec2-api-sg`).
2. **Privasi Bucket S3 (Block All Public Access + Presigned URL):**
   - Akses langsung tanpa presigned token (`https://task-tracker-files-075858439705.s3.ap-southeast-2.amazonaws.com/tasks/1/sample-evidence.txt`)
   - **Hasil:** HTTP Status **`403`** (Access Denied), sedangkan melalui **Presigned URL** berhasil (`200 OK`).
3. **Manajemen Kredensial:**
   - EC2 mengakses S3 menggunakan **IAM Role (`ec2-task-tracker-role`)** tanpa menyimpan Access Key / Secret Key di source code atau `.env`.
   - Port SSH (`22`) pada `ec2-api-sg` dibatasi hanya untuk IP pemilik (`My IP`).

---

## 4. Uji Kegagalan & Pemulihan (*Failure & Recovery Test*)
- **Skenario:** Mensimulasikan crash pada proses aplikasi (`sudo kill -9` terhadap PID proses container `task-api`).
- **Log Eksekusi:**
  - `Before crash PID=30385`
  - `sudo kill -9 30385`
  - `After auto-recovery PID=30530`
  - `docker ps`: `task-api | Up 2 seconds`
  - `GET /health`: `{"status":"ok","database":"connected","s3_configured":true,"host":"5f4f1e63dc29","timestamp":"2026-12-05T06:00:21.724827+00:00"}`
- **Kesimpulan:** Kebijakan `--restart unless-stopped` pada Docker berhasil memulihkan container secara otomatis dalam hitungan detik dan kembali terhubung ke RDS PostgreSQL.
