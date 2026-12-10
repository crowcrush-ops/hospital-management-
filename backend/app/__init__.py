import os
from pathlib import Path

from flask import Flask

try:
    from ..config import Config
    from ..extensions import csrf, db, login_manager, mail
except ImportError:
    from config import Config
    from extensions import csrf, db, login_manager, mail


def create_app(config_object=None):
    project_root = Path(__file__).resolve().parents[2]
    frontend_dir = project_root / "frontend"

    app = Flask(
        __name__,
        template_folder=str(frontend_dir / "templates"),
        static_folder=str(frontend_dir / "static"),
        static_url_path="/static",
    )
    app.config.from_object(config_object or Config)

    db.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to access the receptionist dashboard."
    login_manager.login_message_category = "warning"

    try:
        from .models import Staff
    except ImportError:
        from app.models import Staff

    @login_manager.user_loader
    def load_user(staff_id):
        return db.session.get(Staff, int(staff_id))

    try:
        from .routes.public import public_bp
        from .routes.auth import auth_bp
        from .routes.reception import reception_bp
        from .routes.admin import admin_bp
    except ImportError:
        from routes.public import public_bp
        from routes.auth import auth_bp
        from routes.reception import reception_bp
        from routes.admin import admin_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(reception_bp)
    app.register_blueprint(admin_bp)

    def doctor_display_name(value):
        name = str(value or "").strip()
        if name.lower().startswith("dr."):
            return name
        if name.lower().startswith("dr "):
            return f"Dr. {name[3:].strip()}"
        return f"Dr. {name}" if name else ""

    app.jinja_env.globals["doctor_display_name"] = doctor_display_name

    @app.cli.command("init-db")
    def init_db_command():
        db.create_all()
        print("Database tables created.")

    @app.cli.command("seed")
    def seed_command():
        try:
            from .seed import seed_database
        except ImportError:
            from app.seed import seed_database
        seed_database()
        print("Sample hospital data seeded.")

    @app.cli.command("upgrade-db")
    def upgrade_db_command():
        from sqlalchemy import inspect, text
        db.create_all()
        inspector = inspect(db.engine)

        def ensure_columns(table, columns):
            existing = {column["name"] for column in inspector.get_columns(table)}
            for name, ddl in columns.items():
                if name not in existing:
                    db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
                    db.session.commit()

        ensure_columns("departments", {"is_active": "BOOLEAN NOT NULL DEFAULT 1"})
        ensure_columns("doctors", {
            "room_number": "VARCHAR(20)",
            "consultation_fee": "FLOAT DEFAULT 0",
            "schedule": "TEXT",
            "available_days": "VARCHAR(100) DEFAULT 'Monday,Tuesday,Wednesday,Thursday,Friday'",
            "consultation_start": "TIME",
            "consultation_end": "TIME",
            "slot_duration": "INTEGER NOT NULL DEFAULT 30",
            "max_per_slot": "INTEGER NOT NULL DEFAULT 4",
        })
        ensure_columns("appointment_requests", {
            "rescheduled_date": "DATE",
            "preferred_time": "TIME",
        })

        from datetime import time
        from .models import AppointmentRequest, QueueEntry, Doctor
        for doctor in Doctor.query.all():
            if not doctor.available_days:
                doctor.available_days = "Monday,Tuesday,Wednesday,Thursday,Friday"
            if doctor.consultation_start is None:
                doctor.consultation_start = time(9, 0)
            if doctor.consultation_end is None:
                doctor.consultation_end = time(17, 0)
            if doctor.slot_duration is None:
                doctor.slot_duration = 30
            if doctor.max_per_slot is None:
                doctor.max_per_slot = 4
        db.session.commit()
        for appointment in AppointmentRequest.query.all():
            if appointment.queue_entry is not None:
                continue
            target_date = appointment.rescheduled_date or appointment.preferred_date
            count = QueueEntry.query.filter_by(
                doctor_id=appointment.doctor_id,
                queue_date=target_date,
            ).count()
            doctor_name = appointment.doctor.name
            prefix = "".join(
                part[0] for part in doctor_name.replace("Dr.", "").strip().split()[:2]
            ).upper() or "A"
            db.session.add(QueueEntry(
                appointment=appointment,
                doctor=appointment.doctor,
                token_number=f"{prefix}{count + 1:03d}",
                queue_date=target_date,
                position=count + 1,
                estimated_wait_minutes=count * 10,
                room_number=appointment.doctor.room_number,
                status="Waiting",
            ))
        db.session.commit()
        print("Database upgraded. Existing records were preserved.")

    return app
