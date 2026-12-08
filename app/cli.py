import os

import click
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User


def register_cli(app):
    @app.cli.command("create-admin")
    def create_admin():
        """Create the admin from ADMIN_USERNAME and ADMIN_PASSWORD."""
        username = os.environ.get("ADMIN_USERNAME", "").strip()
        password = os.environ.get("ADMIN_PASSWORD", "")
        if not username or len(password) < 12:
            raise click.ClickException(
                "Set ADMIN_USERNAME and an ADMIN_PASSWORD of 12+ characters."
            )
        user = User.query.filter_by(username=username).first()
        if user is None:
            user = User(username=username)
            db.session.add(user)
        elif not user.is_admin:
            raise click.ClickException(
                "That username belongs to a normal user. Pick another."
            )
        user.password_hash = generate_password_hash(password)
        user.is_admin = True
        db.session.commit()
        click.echo(f"Admin '{username}' is ready.")