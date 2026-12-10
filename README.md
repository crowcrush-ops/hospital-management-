# AsterCare Hospital Appointment and Management System

A full-stack Flask application for public appointment booking and secure receptionist management.

## Structure

- `frontend/` - templates, CSS, JavaScript and images
- `backend/` - Flask application, routes, models and configuration
- `database/` - SQLite local database and database documentation

## Local setup

```powershell
cd backend
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt

# From the hospital2 project root, make the backend package importable
$env:PYTHONPATH=".."
flask --app wsgi:app init-db
flask --app wsgi:app seed
flask --app wsgi:app run --debug
```

Open `http://127.0.0.1:5000`.

Development receptionist login:

- Email: `reception@hospital.com`
- Password: `Reception@123`

Change this password before deploying.

## Upgrade an existing database

Run once after pulling this upgrade:

```powershell
cd backend
flask --app wsgi:app upgrade-db
flask --app wsgi:app seed
```

This upgrades existing tables in place and preserves appointment records.

## Production deployment

1. Push the project to GitHub.
2. Create a Render Blueprint using `render.yaml`.
3. Add the generated PostgreSQL database URL to `DATABASE_URL`.
4. Set a strong `SECRET_KEY`.
5. Deploy and initialize/seed with the Render Shell:

```bash
flask --app wsgi:app init-db
flask --app wsgi:app seed
```

Patients do not require accounts. Only `/reception/login` provides staff authentication.
