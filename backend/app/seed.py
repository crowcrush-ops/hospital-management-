from datetime import time
from werkzeug.security import generate_password_hash

try:
    from ..extensions import db
    from .models import Department, Doctor, Staff
except ImportError:
    from extensions import db
    from app.models import Department, Doctor, Staff


def seed_database():
    db.create_all()
    departments_data = [
        ("Cardiology", "Advanced heart care and cardiac diagnostics.", "bi-heart-pulse"),
        ("Neurology", "Specialized care for brain and nervous system conditions.", "bi-lungs"),
        ("Orthopedics", "Bone, joint and mobility treatment.", "bi-person-walking"),
        ("Pediatrics", "Comprehensive healthcare for infants and children.", "bi-bandaid"),
    ]
    departments = {}
    for name, description, icon in departments_data:
        department = Department.query.filter_by(name=name).first()
        if not department:
            department = Department(name=name, description=description, icon=icon)
            db.session.add(department)
            db.session.flush()
        departments[name] = department

    doctors_data = [
        ("Dr. Sidik", "Senior Cardiologist", "MD, DM Cardiology", 14, "Cardiology", "Expert in preventive cardiology and complex cardiac care."),
        ("Dr. Deepak", "Neurologist", "MD, DM Neurology", 11, "Neurology", "Provides evidence-based diagnosis and treatment for neurological conditions."),
        ("Dr. Hariharan", "Orthopedic Surgeon", "MS Orthopedics", 9, "Orthopedics", "Specializes in joint replacement and sports injury management."),
        ("Dr. Gobinath", "Consultant Pediatrician", "MD Pediatrics", 12, "Pediatrics", "Dedicated to compassionate and family-centered child healthcare."),
    ]
    doctor_photos = [
        "/static/images/sidik-doctor.jpeg",
        "https://images.unsplash.com/photo-1622253692010-333f2da6031d?auto=format&fit=crop&w=700&q=85",
        "/static/images/hariharan-doctor.png",
        "/static/images/gobinath-doctor.png",
    ]
    doctor_index = 0
    for name, specialization, qualification, experience, department_name, description in doctors_data:
        if not Doctor.query.filter_by(name=name).first():
            db.session.add(Doctor(
                name=name,
                specialization=specialization,
                qualification=qualification,
                experience=experience,
                department=departments[department_name],
                description=description,
                photo_url=doctor_photos[doctor_index],
                is_available=True,
                available_days="Monday,Tuesday,Wednesday,Thursday,Friday",
                consultation_start=time(9, 0),
                consultation_end=time(17, 0),
                slot_duration=30,
                max_per_slot=4,
            ))
        doctor_index += 1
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

    receptionist = Staff.query.filter_by(email="reception@hospital.com").first()
    if not receptionist:
        receptionist = Staff(
            name="Hospital Reception",
            email="reception@hospital.com",
            role="receptionist",
            is_active=True,
            password_hash=generate_password_hash("Reception@123"),
        )
        db.session.add(receptionist)
    admin_email = __import__("os").environ.get("ADMIN_EMAIL", "admin@hospital.com")
    admin_password = __import__("os").environ.get("ADMIN_PASSWORD", "Admin@123")
    administrator = Staff.query.filter_by(email=admin_email.lower()).first()
    if not administrator:
        administrator = Staff(
            name="Hospital Administrator",
            email=admin_email.lower(),
            role="admin",
            is_active=True,
            password_hash=generate_password_hash(admin_password),
        )
        db.session.add(administrator)
    db.session.commit()
