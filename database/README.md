# Database

Local SQLite development database is stored as `database/hospital.db`.

The PostgreSQL `DATABASE_URL` must be supplied in production. The application also supports legacy `postgres://` URLs.

For existing installations, run `flask --app wsgi:app upgrade-db` from `backend/`.
This adds missing columns and queue/email tables without deleting existing records.

Initialize and seed locally:

```powershell
cd backend
$env:PYTHONPATH=".."
flask --app wsgi:app seed
```
