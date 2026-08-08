from flask import Blueprint, jsonify

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    return jsonify({
        "name": "CropTech Console API",
        "status": "ok",
        "phase": "2-intelligence-layer",
    })


@main_bp.route("/api/health")
def health():
    return jsonify({"status": "ok"})
