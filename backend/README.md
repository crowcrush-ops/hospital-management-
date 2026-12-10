# Hospital Management Backend

Run locally from the project root:

```powershell
cd backend
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH=".."
python -c "from app import create_app; app=create_app(); app.app_context().push(); from extensions import db; db.create_all(); import app.seed as s"
flask --app wsgi:app seed
flask --app wsgi:app run --debug
```

Open `http://127.0.0.1:5000`.
