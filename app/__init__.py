from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import Config

from app.extensions import db, login

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login.init_app(app)

    from app.routes.main import bp as main_bp
    app.register_blueprint(main_bp)

    from app.routes.auth import bp as auth_bp
    app.register_blueprint(auth_bp)

    from app.models import User
    @login.user_loader
    def load_user(id):
        return User.query.get(int(id))

    # Initialize background scheduler (only once, prevent overlap in auto-reload mode)
    import os
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true" or not app.debug:
        from app.services.etl_scheduler import init_scheduler
        init_scheduler(app)

    return app
