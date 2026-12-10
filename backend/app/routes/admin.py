from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf import FlaskForm
from wtforms import BooleanField, FloatField, IntegerField, StringField, TextAreaField, SelectField, TimeField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

try:
    from ...extensions import db
    from ..models import Department, Doctor, AppointmentRequest
except ImportError:
    from extensions import db
    from app.models import Department, Doctor, AppointmentRequest


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


class DoctorForm(FlaskForm):
    name = StringField("Doctor name", validators=[DataRequired(), Length(max=120)])
    specialization = StringField("Specialization", validators=[DataRequired(), Length(max=120)])
    qualification = StringField("Qualification", validators=[DataRequired(), Length(max=180)])
    experience = IntegerField("Experience", validators=[DataRequired(), NumberRange(min=0, max=70)])
    description = TextAreaField("Description", validators=[Optional(), Length(max=2000)])
    photo_url = StringField("Photograph URL", validators=[Optional(), Length(max=255)])
    room_number = StringField("Room number", validators=[Optional(), Length(max=20)])
    consultation_fee = FloatField("Consultation fee", validators=[Optional(), NumberRange(min=0)])
    department_id = SelectField("Department", coerce=int, validators=[DataRequired()])
    is_available = BooleanField("Available")
    available_days = StringField("Available days", validators=[Optional(), Length(max=100)])
    consultation_start = TimeField("Consultation start", validators=[Optional()])
    consultation_end = TimeField("Consultation end", validators=[Optional()])
    slot_duration = IntegerField("Slot duration (minutes)", validators=[Optional(), NumberRange(min=15, max=240)])
    max_per_slot = IntegerField("Maximum patients per slot", validators=[Optional(), NumberRange(min=1, max=20)])


class DepartmentForm(FlaskForm):
    name = StringField("Department name", validators=[DataRequired(), Length(max=120)])
    description = TextAreaField("Description", validators=[Optional(), Length(max=2000)])
    icon = StringField("Bootstrap icon", validators=[Optional(), Length(max=60)])
    is_active = BooleanField("Active")


@admin_bp.route("/")
@admin_bp.route("")
@login_required
def admin_index():
    if current_user.role not in ("admin", "administrator"):
        flash("Administrator access is required.", "danger")
        return redirect(url_for("reception.dashboard"))
    counts = {
        "appointments": AppointmentRequest.query.count(),
        "doctors": Doctor.query.count(),
        "departments": Department.query.count(),
        "new": AppointmentRequest.query.filter_by(status="New Request").count(),
        "confirmed": AppointmentRequest.query.filter_by(status="Confirmed").count(),
        "cancelled": AppointmentRequest.query.filter_by(status="Cancelled").count(),
        "completed": AppointmentRequest.query.filter_by(status="Completed").count(),
    }
    return render_template("reception/admin_dashboard.html", counts=counts)


@admin_bp.route("/doctors")
@login_required
def doctors():
    if current_user.role not in ("admin", "administrator"):
        return redirect(url_for("reception.dashboard"))
    return render_template("reception/doctors.html", doctors=Doctor.query.order_by(Doctor.name).all())


@admin_bp.route("/doctors/new", methods=["GET", "POST"])
@admin_bp.route("/doctors/<int:doctor_id>/edit", methods=["GET", "POST"])
@login_required
def doctor_form(doctor_id=None):
    if current_user.role not in ("admin", "administrator"):
        return redirect(url_for("reception.dashboard"))
    doctor = db.session.get(Doctor, doctor_id) if doctor_id else None
    form = DoctorForm(obj=doctor)
    form.department_id.choices = [(d.id, d.name) for d in Department.query.order_by(Department.name)]
    if form.validate_on_submit():
        if doctor is None:
            doctor = Doctor()
        form.populate_obj(doctor)
        db.session.add(doctor)
        db.session.commit()
        flash("Doctor saved successfully.", "success")
        return redirect(url_for("admin.doctors"))
    return render_template("reception/doctor_form.html", form=form, doctor=doctor)


@admin_bp.route("/doctors/<int:doctor_id>/toggle", methods=["POST"])
@login_required
def toggle_doctor(doctor_id):
    if current_user.role not in ("admin", "administrator"):
        return redirect(url_for("reception.dashboard"))
    doctor = db.session.get(Doctor, doctor_id)
    if doctor:
        doctor.is_available = not doctor.is_available
        db.session.commit()
        flash("Doctor availability updated.", "success")
    return redirect(url_for("admin.doctors"))


@admin_bp.route("/departments")
@login_required
def departments():
    if current_user.role not in ("admin", "administrator"):
        return redirect(url_for("reception.dashboard"))
    return render_template("reception/departments.html", departments=Department.query.order_by(Department.name).all())


@admin_bp.route("/departments/<int:department_id>/toggle", methods=["POST"])
@login_required
def toggle_department(department_id):
    if current_user.role not in ("admin", "administrator"):
        return redirect(url_for("reception.dashboard"))
    department = db.session.get(Department, department_id)
    if department:
        department.is_active = not department.is_active
        db.session.commit()
        flash("Department status updated.", "success")
    return redirect(url_for("admin.departments"))


@admin_bp.route("/departments/new", methods=["GET", "POST"])
@admin_bp.route("/departments/<int:department_id>/edit", methods=["GET", "POST"])
@login_required
def department_form(department_id=None):
    if current_user.role not in ("admin", "administrator"):
        return redirect(url_for("reception.dashboard"))
    department = db.session.get(Department, department_id) if department_id else None
    form = DepartmentForm(obj=department)
    if form.validate_on_submit():
        if department is None:
            department = Department()
        form.populate_obj(department)
        db.session.add(department)
        db.session.commit()
        flash("Department saved successfully.", "success")
        return redirect(url_for("admin.departments"))
    return render_template("reception/department_form.html", form=form, department=department)
