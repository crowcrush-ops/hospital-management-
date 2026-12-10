import sys
from pathlib import Path

project_root = Path(__file__).resolve().parents[1]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.app import create_app

app = create_app()

with app.app_context():
    from backend.extensions import db
    db.create_all()
    try:
        from backend.app.seed import seed_database
        seed_database()
    except Exception:
        app.logger.exception("Database startup seeding failed")
