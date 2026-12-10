from datetime import date, datetime, timezone
import secrets

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

try:
    from ..extensions import db
except ImportError:
    from extensions import db


class Department(db.Model):
    __tablename__ = "departments"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    description = db.Column(db.Text)
    icon = db.Column(db.String(60), default="bi-hospital")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    doctors = db.relationship("Doctor", back_populates="department")


class Staff(db.Model, UserMixin):
    __tablename__ = "staff"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(40), nullable=False, default="receptionist")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Doctor(db.Model):
    __tablename__ = "doctors"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    specialization = db.Column(db.String(120), nullable=False)
    qualification = db.Column(db.String(180), nullable=False)
    experience = db.Column(db.Integer, nullable=False, default=0)
    description = db.Column(db.Text)
    photo_url = db.Column(db.String(255))
    is_available = db.Column(db.Boolean, nullable=False, default=True)
    room_number = db.Column(db.String(20))
    consultation_fee = db.Column(db.Float, default=0)
    schedule = db.Column(db.Text)
    available_days = db.Column(db.String(100), default="Monday,Tuesday,Wednesday,Thursday,Friday")
    consultation_start = db.Column(db.Time)
    consultation_end = db.Column(db.Time)
    slot_duration = db.Column(db.Integer, nullable=False, default=30)
    max_per_slot = db.Column(db.Integer, nullable=False, default=4)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"), nullable=False)
    department = db.relationship("Department", back_populates="doctors")
    appointments = db.relationship("AppointmentRequest", back_populates="doctor")


class AppointmentRequest(db.Model):
    __tablename__ = "appointment_requests"
    id = db.Column(db.Integer, primary_key=True)
    reference_number = db.Column(db.String(20), nullable=False, unique=True, index=True)
    patient_name = db.Column(db.String(120), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(180), nullable=False)
    phone = db.Column(db.String(25), nullable=False)
    preferred_date = db.Column(db.Date, nullable=False)
    preferred_time = db.Column(db.Time)
    rescheduled_date = db.Column(db.Date)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=False)
    doctor = db.relationship("Doctor", back_populates="appointments")
    status = db.Column(db.String(30), nullable=False, default="New Request")
    internal_notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    histories = db.relationship("AppointmentStatusHistory", back_populates="appointment", cascade="all, delete-orphan", order_by="AppointmentStatusHistory.created_at")
    email_deliveries = db.relationship("EmailDelivery", back_populates="appointment", cascade="all, delete-orphan")
    queue_entry = db.relationship("QueueEntry", back_populates="appointment", uselist=False)

    @staticmethod
    def generate_reference():
        return f"HOSP-{secrets.token_hex(4).upper()}"


class AppointmentStatusHistory(db.Model):
    __tablename__ = "appointment_status_history"
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointment_requests.id"), nullable=False)
    old_status = db.Column(db.String(30))
    new_status = db.Column(db.String(30), nullable=False)
    changed_by = db.Column(db.String(120))
    note = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    appointment = db.relationship("AppointmentRequest", back_populates="histories")


class EmailDelivery(db.Model):
    __tablename__ = "email_deliveries"
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointment_requests.id"), nullable=False)
    recipient = db.Column(db.String(180), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Pending")
    provider_message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    sent_at = db.Column(db.DateTime)
    appointment = db.relationship("AppointmentRequest", back_populates="email_deliveries")


class QueueEntry(db.Model):
    __tablename__ = "queue_entries"
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointment_requests.id"), nullable=False, unique=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=False)
    token_number = db.Column(db.String(20), nullable=False)
    queue_date = db.Column(db.Date, nullable=False, default=date.today)
    status = db.Column(db.String(30), nullable=False, default="Waiting")
    position = db.Column(db.Integer, nullable=False, default=1)
    estimated_wait_minutes = db.Column(db.Integer)
    room_number = db.Column(db.String(20))
    called_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    appointment = db.relationship("AppointmentRequest", back_populates="queue_entry")
    doctor = db.relationship("Doctor")
