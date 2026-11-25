from flask import Flask
from pathlib import Path
from .db import init_db, seed_demo_data

def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "kashup-local-development-only-change-before-deploy")
    app.config["DATABASE"] = str(Path(app.root_path).parent / "instance" / "kashup.sqlite3")
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)

    from .routes import bp
    from .services.finance import settings

    @app.context_processor
    def inject_business_context():
        try:
            return {"business_name": settings(app.config["DATABASE"]).get("business_name", "Your business")}
        except Exception:
            return {"business_name": "Your business"}

    app.register_blueprint(bp)

    with app.app_context():
        init_db(app.config["DATABASE"])
        seed_demo_data(app.config["DATABASE"])

    return app

import os
