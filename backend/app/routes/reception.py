from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf import FlaskForm
from wtforms import SelectField, TextAreaField, DateField
from wtforms.validators import DataRequired, Length, Optional
from sqlalchemy import or_, func, Date

try:
    from ...extensions import db
    from ..models import AppointmentRequest, AppointmentStatusHistory, Doctor, QueueEntry, Department
    from ..notifications import send_status_notification
except ImportError:
    from extensions import db
    from app.models import AppointmentRequest, AppointmentStatusHistory, Doctor, QueueEntry, Department
    from app.notifications import send_status_notification


reception_bp = Blueprint("reception", __name__, url_prefix="/reception")

STATUS_OPTIONS = [
    "New Request", "Contacted", "Confirmed", "Waiting",
    "In Consultation", "Completed", "Cancelled", "Rescheduled",
]
from datetime import date, timedelta
from secrets import token_hex


class StatusForm(FlaskForm):
    status = SelectField("Appointment Status", choices=[(status, status) for status in STATUS_OPTIONS], validators=[DataRequired()])
    note = TextAreaField("Status note", validators=[Optional(), Length(max=1000)])
    rescheduled_date = DateField("Rescheduled date", validators=[Optional()])


class NoteForm(FlaskForm):
    note = TextAreaField("Internal receptionist notes", validators=[DataRequired(), Length(min=1, max=2000)])


def ensure_queue_token(appointment):
    if appointment.queue_entry:
        target_date = appointment.rescheduled_date or appointment.preferred_date
        appointment.queue_entry.queue_date = target_date
        return appointment.queue_entry

    target_date = appointment.rescheduled_date or appointment.preferred_date
    doctor = appointment.doctor
    count = QueueEntry.query.filter_by(
        doctor_id=doctor.id,
        queue_date=target_date,
    ).count()
    prefix = "".join(
        part[0] for part in doctor.name.replace("Dr.", "").strip().split()[:2]
    ).upper() or "A"
    entry = QueueEntry(
        appointment=appointment,
        doctor=doctor,
        token_number=f"{prefix}{count + 1:03d}",
        queue_date=target_date,
        position=count + 1,
        estimated_wait_minutes=count * 10,
        room_number=doctor.room_number,
        status="Waiting",
    )
    db.session.add(entry)
    return entry


@reception_bp.route("/dashboard")
@login_required
def dashboard():
    counts = {status: AppointmentRequest.query.filter_by(status=status).count() for status in STATUS_OPTIONS}
    counts["total"] = AppointmentRequest.query.count()
    counts["doctors"] = Doctor.query.count()
    counts["departments"] = Department.query.count()
    counts["today"] = AppointmentRequest.query.filter(AppointmentRequest.preferred_date == date.today()).count()
    counts["completed"] = AppointmentRequest.query.filter_by(status="Completed").count()
    recent = AppointmentRequest.query.order_by(AppointmentRequest.created_at.desc()).limit(8).all()
    daily_labels = []
    daily_values = []
    for offset in range(6, -1, -1):
        day = date.today() - timedelta(days=offset)
        daily_labels.append(day.strftime("%a"))
        daily_values.append(AppointmentRequest.query.filter(func.cast(AppointmentRequest.created_at, Date) == day).count())
    status_labels = [status for status in STATUS_OPTIONS if counts.get(status, 0)]
    status_values = [counts.get(status, 0) for status in status_labels]
    return render_template(
        "reception/dashboard.html",
        counts=counts,
        recent=recent,
        daily_labels=daily_labels,
        daily_values=daily_values,
        status_labels=status_labels,
        status_values=status_values,
    )


@reception_bp.route("/appointments")
@login_required
def appointments():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    doctor_id = request.args.get("doctor", "").strip()
    appointment_date = request.args.get("date", "").strip()
    page = request.args.get("page", 1, type=int)
    query = AppointmentRequest.query
    if search:
        like = f"%{search}%"
        query = query.filter(or_(
            AppointmentRequest.patient_name.ilike(like),
            AppointmentRequest.phone.ilike(like),
            AppointmentRequest.reference_number.ilike(like),
        ))
    if status:
        query = query.filter_by(status=status)
    if doctor_id:
        try:
            query = query.filter_by(doctor_id=int(doctor_id))
        except ValueError:
            doctor_id = ""
    if appointment_date:
        try:
            query = query.filter(AppointmentRequest.preferred_date == date.fromisoformat(appointment_date))
        except ValueError:
            appointment_date = ""
    pagination = query.order_by(AppointmentRequest.created_at.desc()).paginate(page=page, per_page=15, error_out=False)
    doctors = Doctor.query.filter_by(is_available=True).order_by(Doctor.name).all()
    return render_template(
        "reception/appointments.html",
        appointments=pagination.items,
        pagination=pagination,
        statuses=STATUS_OPTIONS,
        doctors=doctors,
        search=search,
        status=status,
        doctor_id=doctor_id,
        appointment_date=appointment_date,
    )


@reception_bp.route("/appointments/<int:appointment_id>", methods=["GET", "POST"])
@login_required
def appointment_details(appointment_id):
    appointment = db.session.get(AppointmentRequest, appointment_id)
    if appointment is None:
        flash("Appointment not found.", "danger")
        return redirect(url_for("reception.appointments"))

    status_form = StatusForm()
    note_form = NoteForm()
    if request.method == "POST":
        if "status" in request.form and status_form.validate_on_submit():
            old_status = appointment.status
            rescheduled_date = status_form.rescheduled_date.data
            if rescheduled_date and rescheduled_date < date.today():
                flash("The rescheduled date cannot be in the past.", "danger")
                return redirect(url_for("reception.appointment_details", appointment_id=appointment.id))
            if status_form.status.data != old_status or (rescheduled_date and rescheduled_date != appointment.rescheduled_date):
                new_status = status_form.status.data
                if rescheduled_date:
                    appointment.rescheduled_date = rescheduled_date
                    new_status = "Rescheduled"
                appointment.status = new_status
                if new_status in ("Confirmed", "Waiting", "Rescheduled"):
                    ensure_queue_token(appointment)
                db.session.add(AppointmentStatusHistory(
                    appointment=appointment,
                    old_status=old_status,
                    new_status=new_status,
                    changed_by=current_user.email,
                    note=status_form.note.data,
                ))
                db.session.commit()
                sent = send_status_notification(
                    appointment,
                    appointment.status,
                    status_form.note.data,
                )
                flash(
                    "Appointment status updated and patient notified."
                    if sent else "Appointment status updated; email delivery failed or SMTP is not configured.",
                    "success" if sent else "warning",
                )
            else:
                flash("Appointment status is unchanged.", "info")
            return redirect(url_for("reception.appointment_details", appointment_id=appointment.id))

        if "note" in request.form and note_form.validate_on_submit():
            existing = appointment.internal_notes or ""
            new_entry = note_form.note.data.strip()
            appointment.internal_notes = f"{existing}\n{new_entry}".strip() if existing else new_entry
            db.session.commit()
            flash("Internal note saved.", "success")
            return redirect(url_for("reception.appointment_details", appointment_id=appointment.id))

    status_form.status.data = appointment.status
    return render_template(
        "reception/appointment_details.html",
        appointment=appointment,
        status_form=status_form,
        note_form=note_form,
    )


@reception_bp.route("/queue")
@login_required
def queue():
    today = date.today()
    doctors = Doctor.query.filter_by(is_available=True).order_by(Doctor.name).all()
    selected_doctor = request.args.get("doctor", type=int)
    queue_date_value = request.args.get("date", "").strip()
    query = QueueEntry.query
    if selected_doctor:
        query = query.filter_by(doctor_id=selected_doctor)
    if queue_date_value:
        try:
            queue_date_filter = date.fromisoformat(queue_date_value)
            query = query.filter_by(queue_date=queue_date_filter)
        except ValueError:
            pass
    entries = query.order_by(QueueEntry.position, QueueEntry.created_at).all()
    return render_template(
        "reception/queue.html",
        entries=entries,
        doctors=doctors,
        selected_doctor=selected_doctor,
        today=today,
        queue_date_value=queue_date_value,
    )


@reception_bp.route("/queue/generate/<int:appointment_id>", methods=["POST"])
@login_required
def generate_queue_token(appointment_id):
    appointment = db.session.get(AppointmentRequest, appointment_id)
    if appointment is None:
        flash("Appointment not found.", "danger")
        return redirect(url_for("reception.appointments"))
    if appointment.queue_entry:
        flash("This appointment already has an active token.", "warning")
        return redirect(url_for("reception.appointment_details", appointment_id=appointment.id))

    entry = ensure_queue_token(appointment)
    if entry is None:
        flash("Queue tokens are generated for appointments scheduled for today.", "warning")
        return redirect(url_for("reception.appointment_details", appointment_id=appointment.id))
    appointment.status = "Waiting"
    db.session.add(entry)
    db.session.commit()
    flash(f"Queue token {entry.token_number} generated.", "success")
    return redirect(url_for("reception.appointment_details", appointment_id=appointment.id))


def queue_action(entry_id, action):
    entry = db.session.get(QueueEntry, entry_id)
    if entry is None:
        flash("Queue token not found.", "danger")
        return redirect(url_for("reception.queue"))

    from datetime import datetime, timezone
    if action == "call":
        active = QueueEntry.query.filter(
            QueueEntry.doctor_id == entry.doctor_id,
            QueueEntry.queue_date == entry.queue_date,
            QueueEntry.status == "In Consultation",
            QueueEntry.id != entry.id,
        ).first()
        if active:
            flash(f"{entry.doctor.name} is already consulting token {active.token_number}. Complete it before calling another patient.", "warning")
            return redirect(url_for("reception.queue", doctor=entry.doctor_id))
        entry.status = "In Consultation"
        entry.called_at = datetime.now(timezone.utc)
        entry.appointment.status = "In Consultation"
        db.session.add(AppointmentStatusHistory(
            appointment=entry.appointment,
            old_status="Waiting",
            new_status="In Consultation",
            changed_by=current_user.email,
        ))
    elif action == "skip":
        entry.status = "Skipped"
        entry.appointment.status = "Waiting"
    elif action == "recall":
        entry.status = "Waiting"
        entry.appointment.status = "Waiting"
    elif action == "complete":
        entry.status = "Completed"
        entry.completed_at = datetime.now(timezone.utc)
        entry.appointment.status = "Completed"
        db.session.add(AppointmentStatusHistory(
            appointment=entry.appointment,
            old_status="In Consultation",
            new_status="Completed",
            changed_by=current_user.email,
        ))
    elif action == "waiting":
        entry.status = "Waiting"
    db.session.commit()
    return redirect(url_for(
        "reception.queue",
        doctor=entry.doctor_id,
        date=entry.queue_date.isoformat(),
    ))


@reception_bp.route("/queue/<int:entry_id>/call", methods=["POST"])
@login_required
def call_queue(entry_id):
    return queue_action(entry_id, "call")


@reception_bp.route("/queue/<int:entry_id>/skip", methods=["POST"])
@login_required
def skip_queue(entry_id):
    return queue_action(entry_id, "skip")


@reception_bp.route("/queue/<int:entry_id>/recall", methods=["POST"])
@login_required
def recall_queue(entry_id):
    return queue_action(entry_id, "recall")


@reception_bp.route("/queue/<int:entry_id>/complete", methods=["POST"])
@login_required
def complete_queue(entry_id):
    return queue_action(entry_id, "complete")


@reception_bp.route("/queue/call-next", methods=["POST"])
@login_required
def call_next_queue():
    doctor_id = request.form.get("doctor_id", type=int)
    queue_date_value = request.form.get("queue_date", "").strip()
    target_queue_date = date.today()
    if queue_date_value:
        try:
            target_queue_date = date.fromisoformat(queue_date_value)
        except ValueError:
            pass
    if not doctor_id:
        flash("Select a doctor before calling the next patient.", "warning")
        return redirect(url_for("reception.queue"))

    active = QueueEntry.query.filter(
        QueueEntry.doctor_id == doctor_id,
        QueueEntry.queue_date == target_queue_date,
        QueueEntry.status == "In Consultation",
    ).first()
    if active:
        flash(f"{active.token_number} is already in consultation.", "warning")
        return redirect(url_for("reception.queue", doctor=doctor_id))

    next_entry = QueueEntry.query.filter(
        QueueEntry.doctor_id == doctor_id,
        QueueEntry.queue_date == target_queue_date,
        QueueEntry.status.in_(["Waiting", "Skipped"]),
    ).order_by(QueueEntry.position, QueueEntry.created_at).first()
    if next_entry is None:
        flash("No waiting patients for this doctor.", "info")
        return redirect(url_for("reception.queue", doctor=doctor_id))

    return queue_action(next_entry.id, "call")


@reception_bp.route("/queue/<int:entry_id>/complete-next", methods=["POST"])
@login_required
def complete_and_call_next(entry_id):
    entry = db.session.get(QueueEntry, entry_id)
    if entry is None:
        flash("Queue token not found.", "danger")
        return redirect(url_for("reception.queue"))

    response = queue_action(entry_id, "complete")
    db.session.commit()
    call_form = {"doctor_id": str(entry.doctor_id)}
    active = QueueEntry.query.filter(
        QueueEntry.doctor_id == entry.doctor_id,
        QueueEntry.queue_date == entry.queue_date,
        QueueEntry.status == "In Consultation",
    ).first()
    if active is None:
        next_entry = QueueEntry.query.filter(
            QueueEntry.doctor_id == entry.doctor_id,
            QueueEntry.queue_date == entry.queue_date,
            QueueEntry.status.in_(["Waiting", "Skipped"]),
        ).order_by(QueueEntry.position, QueueEntry.created_at).first()
        if next_entry:
            queue_action(next_entry.id, "call")
            flash(f"{entry.token_number} completed. Calling {next_entry.token_number}.", "success")
    return response
