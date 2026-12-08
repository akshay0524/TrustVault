from flask import Flask,render_template

from app.config import Config
from app.extensions import csrf, db, login_manager, migrate


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY is not set")

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    csrf.init_app(app)

    from app import models  # noqa: F401  (so migrations can see the tables)
    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp)
    from app.documents import bp as docs_bp
    app.register_blueprint(docs_bp)
    from app.cli import register_cli
    register_cli(app)
    from app.audit_page import bp as audit_bp
    app.register_blueprint(audit_bp)

    @app.route("/")
    def home():
       return render_template("home.html")

    @app.route("/health")
    def health():
        return {"status": "ok"}

    return app