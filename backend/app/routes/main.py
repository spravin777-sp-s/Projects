from flask import Blueprint, jsonify

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    return jsonify({
        "name": "CropTech Console API",
        "status": "ok",
        "phase": "1-mvp-farmer-os",
    })


@main_bp.route("/api/health")
def health():
    return jsonify({"status": "ok"})
