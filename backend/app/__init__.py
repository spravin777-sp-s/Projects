import os

from flask import Flask, jsonify
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from app.config import get_config
from app.extensions import cors, db, jwt, migrate


def create_app(config_object=None):
    app = Flask(__name__)
    app.config.from_object(config_object or get_config())

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app, origins=app.config["CORS_ORIGINS"], supports_credentials=True)

    # Rate-limiting (Part L.6 — scale hardening). In-memory for dev; set
    # RATELIMIT_STORAGE_URI to a Redis URL in production for multi-worker.
    limiter = Limiter(
        key_func=get_remote_address,
        app=app,
        default_limits=["200 per minute", "5 per second"],
        storage_uri=app.config.get("RATELIMIT_STORAGE_URI", "memory://"),
        headers_enabled=True,
    )
    app.limiter = limiter  # so routes can apply stricter limits if needed

    from app import models  # noqa: F401  (register models for migrations)

    from app.routes.main import main_bp
    from app.routes.auth import auth_bp
    from app.routes.onboarding import onboarding_bp
    from app.routes.farms import farms_bp
    from app.routes.tasks import tasks_bp
    from app.routes.notifications import notifications_bp
    from app.routes.weather import weather_bp
    from app.routes.finance import finance_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.ai import ai_bp
    from app.routes.scan import scan_bp
    from app.routes.company import company_bp
    from app.routes.marketplace import marketplace_bp
    from app.routes.equipment_labor import equipment_bp, labor_bp
    from app.routes.schemes import schemes_bp
    from app.routes.regional_alerts import regional_bp
    from app.routes.experts import experts_bp
    from app.routes.community import community_bp
    from app.routes.gamification import gamification_bp
    from app.routes.admin import admin_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(onboarding_bp, url_prefix="/api/onboarding")
    app.register_blueprint(farms_bp, url_prefix="/api/farms")
    app.register_blueprint(tasks_bp, url_prefix="/api/tasks")
    app.register_blueprint(notifications_bp, url_prefix="/api/notifications")
    app.register_blueprint(weather_bp, url_prefix="/api/weather")
    app.register_blueprint(finance_bp, url_prefix="/api/finance")
    app.register_blueprint(dashboard_bp, url_prefix="/api/dashboard")
    app.register_blueprint(ai_bp, url_prefix="/api/ai")
    app.register_blueprint(scan_bp, url_prefix="/api/scan")
    app.register_blueprint(company_bp, url_prefix="/api/company")
    app.register_blueprint(marketplace_bp, url_prefix="/api/marketplace")
    app.register_blueprint(equipment_bp, url_prefix="/api/equipment")
    app.register_blueprint(labor_bp, url_prefix="/api/labor")
    app.register_blueprint(schemes_bp, url_prefix="/api/schemes")
    app.register_blueprint(regional_bp, url_prefix="/api/regional-alerts")
    app.register_blueprint(experts_bp, url_prefix="/api/experts")
    app.register_blueprint(community_bp, url_prefix="/api/community")
    app.register_blueprint(gamification_bp, url_prefix="/api/gamification")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")

    # Stricter rate limits on auth endpoints (Part L.6 — brute-force resistance)
    from app.routes.auth import login as _login, register as _register
    from app.routes.auth import _LOGIN_LIMIT, _REGISTER_LIMIT
    limiter.limit(_LOGIN_LIMIT)(_login)
    limiter.limit(_REGISTER_LIMIT)(_register)

    @jwt.user_lookup_loader
    def _user_lookup(_jwt_header, jwt_data):
        from app.models.user import User
        from app.extensions import db as _db
        identity = jwt_data["sub"]
        try:
            uid = int(identity)
        except (TypeError, ValueError):
            return None
        return _db.session.get(User, uid)

    @jwt.expired_token_loader
    def _expired(_h, _d):
        return jsonify({"error": "Token expired"}), 401

    @jwt.invalid_token_loader
    def _invalid(msg):
        return jsonify({"error": "Invalid token", "detail": msg}), 401

    @jwt.unauthorized_loader
    def _unauthorized(msg):
        return jsonify({"error": "Missing authorization", "detail": msg}), 401

    @app.errorhandler(404)
    def _nf(_e):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(405)
    def _mna(_e):
        return jsonify({"error": "Method not allowed"}), 405

    @app.errorhandler(500)
    def _ise(e):
        app.logger.exception("Internal server error: %s", e)
        return jsonify({"error": "Internal server error"}), 500

    return app
