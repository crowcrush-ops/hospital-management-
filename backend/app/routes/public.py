from datetime import date, datetime, time, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_wtf import FlaskForm
from wtforms import IntegerField, SelectField, StringField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional, ValidationError

try:
    from ...extensions import db
    from ..models import AppointmentRequest, Department, Doctor, QueueEntry
except ImportError:
    from extensions import db
    from app.models import AppointmentRequest, Department, Doctor, QueueEntry


public_bp = Blueprint("public", __name__)


def doctor_available_dates(doctor, days_ahead=60):
    available_names = set(
        name.strip()
        for name in (doctor.available_days or "Monday,Tuesday,Wednesday,Thursday,Friday").split(",")
        if name.strip()
    )
    today = date.today()
    dates = []
    for offset in range(days_ahead + 1):
        candidate = today + timedelta(days=offset)
        if candidate.strftime("%A") in available_names:
            dates.append(candidate)
    return dates


def doctor_time_slots(doctor, selected_date):
    start = doctor.consultation_start or time(9, 0)
    end = doctor.consultation_end or time(17, 0)
    duration = doctor.slot_duration or 30
    slots = []
    current = datetime.combine(selected_date, start)
    end_datetime = datetime.combine(selected_date, end)
    while current + timedelta(minutes=duration) <= end_datetime:
        slot = current.time().replace(second=0, microsecond=0)
        if selected_date == date.today() and current <= datetime.now():
            current += timedelta(minutes=duration)
            continue
        count = AppointmentRequest.query.filter_by(
            doctor_id=doctor.id,
            preferred_date=selected_date,
            preferred_time=slot,
        ).count()
        if count < (doctor.max_per_slot or 4):
            slots.append(slot)
        current += timedelta(minutes=duration)
    return slots


class AppointmentForm(FlaskForm):
    patient_name = StringField("Patient Name", validators=[DataRequired(), Length(min=2, max=120)])
    age = IntegerField("Age", validators=[DataRequired(), NumberRange(min=1, max=120)])
    gender = SelectField("Gender", choices=[("", "Select gender"), ("Male", "Male"), ("Female", "Female"), ("Other", "Other")], validators=[DataRequired()])
    doctor_id = SelectField("Preferred Doctor", coerce=int, validators=[DataRequired()])
    email = StringField("Gmail / Email Address", validators=[DataRequired(), Email(), Length(max=180)])
    phone = StringField("Phone Number", validators=[DataRequired(), Length(min=7, max=25)])
    preferred_date = SelectField("Preferred Appointment Date", choices=[], validators=[DataRequired()])
    preferred_time = SelectField("Preferred Appointment Time", choices=[], validators=[DataRequired()])

    def validate_preferred_date(self, field):
        try:
            selected = date.fromisoformat(field.data)
        except (TypeError, ValueError):
            raise ValidationError("Enter a valid appointment date.")
        if selected < date.today():
            raise ValidationError("Appointment date cannot be in the past.")

    def validate_preferred_time(self, field):
        if not field.data:
            raise ValidationError("Select an available appointment time.")


@public_bp.route("/")
def home():
    featured_doctors = Doctor.query.filter_by(is_available=True).limit(4).all()
    departments = Department.query.order_by(Department.name).all()
    return render_template("home.html", featured_doctors=featured_doctors, departments=departments)


@public_bp.route("/about")
def about():
    return render_template("about.html")


@public_bp.route("/doctors")
def doctors():
    doctors_list = Doctor.query.filter_by(is_available=True).join(Department).order_by(Doctor.name).all()
    return render_template("doctors.html", doctors=doctors_list)


@public_bp.route("/contact")
def contact():
    return render_template("contact.html")


@public_bp.route("/book", methods=["GET", "POST"])
def book():
    form = AppointmentForm()
    available_doctors = Doctor.query.filter_by(is_available=True).order_by(Doctor.name).all()
    form.doctor_id.choices = [
        (doctor.id, f"{doctor.name} - {doctor.specialization}")
        for doctor in available_doctors
    ]
    selected_doctor_id = request.form.get("doctor_id", type=int) or request.args.get("doctor", type=int)
    if not selected_doctor_id and available_doctors:
        selected_doctor_id = available_doctors[0].id
    if selected_doctor_id:
        form.doctor_id.data = selected_doctor_id
    selected_doctor = db.session.get(Doctor, selected_doctor_id) if selected_doctor_id else None
    if selected_doctor:
        available_dates = [
            item for item in doctor_available_dates(selected_doctor)
            if doctor_time_slots(selected_doctor, item)
        ]
        form.preferred_date.choices = [
            (item.isoformat(), item.strftime("%A, %d %B %Y"))
            for item in available_dates
        ]
        selected_date_value = request.form.get("preferred_date") or (
            available_dates[0].isoformat() if available_dates else ""
        )
        if selected_date_value:
            try:
                selected_date = date.fromisoformat(selected_date_value)
                form.preferred_time.choices = [
                    (item.strftime("%H:%M"), item.strftime("%I:%M %p"))
                    for item in doctor_time_slots(selected_doctor, selected_date)
                ]
            except ValueError:
                form.preferred_time.choices = []
    else:
        form.preferred_date.choices = []
        form.preferred_time.choices = []
    if form.validate_on_submit():
        doctor = db.session.get(Doctor, form.doctor_id.data)
        if doctor is None:
            form.doctor_id.errors.append("Select a valid doctor.")
            return render_template("book.html", form=form)
        preferred_date = date.fromisoformat(form.preferred_date.data)
        if preferred_date not in doctor_available_dates(doctor):
            form.preferred_date.errors.append("This doctor is not available on the selected date.")
            return render_template("book.html", form=form)
        try:
            preferred_time = datetime.strptime(form.preferred_time.data, "%H:%M").time()
        except (TypeError, ValueError):
            form.preferred_time.errors.append("Select a valid appointment time.")
            return render_template("book.html", form=form)

        if preferred_time not in doctor_time_slots(doctor, preferred_date):
            form.preferred_time.errors.append("This appointment time is no longer available.")
            return render_template("book.html", form=form)
        booked_count = AppointmentRequest.query.filter_by(
            doctor_id=doctor.id,
            preferred_date=preferred_date,
            preferred_time=preferred_time,
        ).count()
        if booked_count >= doctor.max_per_slot:
            form.preferred_time.errors.append("This appointment slot is full. Please choose another time.")
            return render_template("book.html", form=form)
        appointment = AppointmentRequest(
            reference_number=AppointmentRequest.generate_reference(),
            patient_name=form.patient_name.data.strip(),
            age=form.age.data,
            gender=form.gender.data,
            doctor_id=form.doctor_id.data,
            email=form.email.data.strip().lower(),
            phone=form.phone.data.strip(),
            preferred_date=date.fromisoformat(form.preferred_date.data),
            preferred_time=preferred_time,
            status="New Request",
        )
        db.session.add(appointment)
        db.session.commit()
        doctor = appointment.doctor
        count = QueueEntry.query.filter_by(
            doctor_id=doctor.id,
            queue_date=appointment.preferred_date,
        ).count()
        prefix = "".join(
            part[0] for part in doctor.name.replace("Dr.", "").strip().split()[:2]
        ).upper() or "A"
        entry = QueueEntry(
            appointment=appointment,
            doctor=doctor,
            token_number=f"{prefix}{count + 1:03d}",
            queue_date=appointment.preferred_date,
            position=count + 1,
            estimated_wait_minutes=count * 10,
            room_number=doctor.room_number,
            status="Waiting",
        )
        db.session.add(entry)
        db.session.commit()
        return redirect(url_for("public.booking_success", reference=appointment.reference_number))
    return render_template("book.html", form=form)


@public_bp.route("/booking-success")
def booking_success():
    reference = request.args.get("reference", "")
    return render_template("booking_success.html", reference=reference)


@public_bp.route("/api/doctors/<int:doctor_id>/availability")
def doctor_availability(doctor_id):
    doctor = db.session.get(Doctor, doctor_id)
    if doctor is None or not doctor.is_available:
        return {"dates": [], "slots": []}
    candidate_dates = doctor_available_dates(doctor)
    usable_dates = [
        item for item in candidate_dates
        if doctor_time_slots(doctor, item)
    ]
    dates = [
        {"value": item.isoformat(), "label": item.strftime("%A, %d %B %Y")}
        for item in usable_dates
    ]
    selected_date = request.args.get("date")
    slots = []
    if selected_date:
        try:
            parsed_date = date.fromisoformat(selected_date)
            if parsed_date in doctor_available_dates(doctor):
                slots = [
                    {"value": item.strftime("%H:%M"), "label": item.strftime("%I:%M %p")}
                    for item in doctor_time_slots(doctor, parsed_date)
                ]
        except ValueError:
            pass
    return {"dates": dates, "slots": slots}


@public_bp.route("/track", methods=["GET", "POST"])
def track():
    appointment = None
    error = None
    if request.method == "POST":
        reference = request.form.get("reference", "").strip().upper()
        phone = request.form.get("phone", "").strip()
        if reference and phone:
            appointment = AppointmentRequest.query.filter_by(
                reference_number=reference,
                phone=phone,
            ).first()
            if appointment is None:
                error = "We could not match that reference and phone number."
    return render_template("track.html", appointment=appointment, error=error)


@public_bp.route("/waiting-room")
def waiting_room():
    today = date.today()
    entries = QueueEntry.query.filter_by(queue_date=today).order_by(
        QueueEntry.doctor_id,
        QueueEntry.position,
    ).all()
    serving = [entry for entry in entries if entry.status == "In Consultation"]
    return render_template(
        "waiting_room.html",
        entries=entries,
        serving=serving,
    )
