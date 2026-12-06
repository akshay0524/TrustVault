from flask import Blueprint, flash, redirect, render_template, url_for
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.forms import SignupForm
from app.models import User
from flask_login import current_user, login_required, login_user, logout_user
from app.forms import LoginForm
from app.services.audit import log_event
bp = Blueprint("auth", __name__)


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    form = SignupForm()
    if form.validate_on_submit():
        user = User(username=form.username.data.strip().lower())
        user.set_password(form.password.data)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            form.username.errors.append("That username is taken.")
            return render_template("signup.html", form=form)
        flash("Account created.")
        return redirect(url_for("home"))
    return render_template("signup.html", form=form)
@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data.strip().lower()
        user = db.session.execute(
            db.select(User).filter_by(username=username)
        ).scalar_one_or_none()
        if user is not None and user.check_password(form.password.data):
            log_event(user.id, "login")
            db.session.commit()
            login_user(user)
            flash("Logged in.")
            return redirect(url_for("home"))
        flash("Invalid username or password.")
    return render_template("login.html", form=form)
@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("Logged out.")
    return redirect(url_for("auth.login"))