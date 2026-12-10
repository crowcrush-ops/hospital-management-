from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required, login_user, logout_user
from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField
from wtforms.validators import DataRequired, Email
from urllib.parse import urlsplit

try:
    from ..models import Staff
except ImportError:
    from app.models import Staff


auth_bp = Blueprint("auth", __name__)


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])


@auth_bp.route("/reception/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        staff = Staff.query.filter_by(email=form.email.data.strip().lower()).first()
        if staff and staff.is_active and staff.check_password(form.password.data):
            login_user(staff)
            next_page = request.args.get("next")
            if next_page:
                parsed = urlsplit(next_page)
                if parsed.scheme or parsed.netloc:
                    next_page = None
            return redirect(next_page or url_for("reception.dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html", form=form)


@auth_bp.route("/reception/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("public.home"))
