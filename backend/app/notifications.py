from datetime import datetime, timezone

from flask import current_app
from flask_mail import Message

try:
    from backend.extensions import mail, db
    from backend.app.models import EmailDelivery
except ImportError:
    from extensions import mail, db
    from app.models import EmailDelivery


def send_status_notification(appointment, status, note=None):
    subject = f"AsterCare appointment {status}: {appointment.reference_number}"
    date_value = appointment.rescheduled_date or appointment.preferred_date
    body = (
        f"Dear {appointment.patient_name},\n\n"
        f"Your appointment status has been updated to: {status}\n"
        f"Reference ID: {appointment.reference_number}\n"
        f"Doctor: Dr. {appointment.doctor.name}\n"
        f"Appointment date: {date_value.strftime('%d %B %Y')}\n"
    )
    if appointment.preferred_time:
        body += f"Appointment time: {appointment.preferred_time.strftime('%I:%M %p')}\n"
    if note:
        body += f"\nNote: {note}\n"
    body += "\nPlease contact the hospital if you need assistance.\nAsterCare Hospital"

    delivery = EmailDelivery(
        appointment_id=appointment.id,
        recipient=appointment.email,
        subject=subject,
        status="Pending",
    )
    db.session.add(delivery)
    db.session.flush()

    if not current_app.config.get("MAIL_SERVER"):
        delivery.status = "Failed"
        delivery.provider_message = "SMTP is not configured"
        db.session.commit()
        return False

    try:
        message = Message(
            subject=subject,
            recipients=[appointment.email],
            body=body,
            sender=current_app.config["MAIL_DEFAULT_SENDER"],
        )
        mail.send(message)
        delivery.status = "Sent"
        delivery.sent_at = datetime.now(timezone.utc)
        delivery.provider_message = "SMTP delivery accepted"
        db.session.commit()
        return True
    except Exception as exc:
        delivery.status = "Failed"
        delivery.provider_message = str(exc)
        db.session.commit()
        current_app.logger.error("Appointment email failed: %s", exc)
        return False
