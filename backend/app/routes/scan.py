"""Scanner routes: upload scan, view history, confirm/deny analysis, record follow-up.

Per spec Part E.3: always decision support, never a guaranteed diagnosis.
"""

import base64

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.farm import CropAssignment
from app.models.scan import CropScan
from app.services import scanner_service, gamification_service
from app.utils.validators import uid_from_identity

scan_bp = Blueprint("scan", __name__)


@scan_bp.route("", methods=["POST"])
@jwt_required()
def upload_scan():
    """Upload a crop scan photo for AI analysis.

    Accepts multipart/form-data (file upload) or JSON (base64-encoded image).
    Optional: field_id, crop_assignment_id, crop_name.
    """
    uid = uid_from_identity(get_jwt_identity())

    image_data = None
    image_filename = None
    image_mime = "image/jpeg"
    field_id = None
    crop_assignment_id = None
    crop_name = None

    if request.content_type and "multipart/form-data" in request.content_type:
        # File upload
        if "file" not in request.files:
            return jsonify({"error": "No file provided. Use 'file' field for uploads."}), 400
        file = request.files["file"]
        image_data = file.read()
        image_filename = file.filename
        image_mime = file.content_type or "image/jpeg"
        field_id = request.form.get("field_id", type=int)
        crop_assignment_id = request.form.get("crop_assignment_id", type=int)
        crop_name = request.form.get("crop_name")
    else:
        # JSON with base64
        body = request.get_json(silent=True) or {}
        if "image_base64" not in body:
            return jsonify({"error": "No image provided. Use multipart 'file' or JSON 'image_base64'."}), 400
        try:
            image_data = base64.b64decode(body["image_base64"])
        except Exception:
            return jsonify({"error": "Invalid base64 image data"}), 400
        image_mime = body.get("image_mime", "image/jpeg")
        image_filename = body.get("image_filename", "scan.jpg")
        field_id = body.get("field_id")
        crop_assignment_id = body.get("crop_assignment_id")
        crop_name = body.get("crop_name")

    # Validate
    is_valid, error = scanner_service.validate_image(image_data, image_mime)
    if not is_valid:
        return jsonify({"error": error}), 400

    # Resolve crop name from assignment if not provided
    if not crop_name and crop_assignment_id:
        assignment = db.session.get(CropAssignment, crop_assignment_id)
        if assignment:
            crop_name = assignment.crop_name

    scan = scanner_service.analyze_scan(
        owner_id=uid,
        image_data=image_data,
        image_filename=image_filename,
        image_mime=image_mime,
        crop_name=crop_name,
        field_id=field_id,
        crop_assignment_id=crop_assignment_id,
    )

    # Gamification: update scan-upload streak + award badges (Part O.5)
    gamification_result = gamification_service.record_scan_activity(uid)

    result = scan.to_dict()
    result["gamification"] = gamification_result
    return jsonify({"scan": result}), 201


@scan_bp.route("", methods=["GET"])
@jwt_required()
def list_scans():
    """List scan history for the farmer."""
    uid = uid_from_identity(get_jwt_identity())
    field_id = request.args.get("field_id", type=int)

    q = CropScan.query.filter_by(owner_id=uid)
    if field_id:
        q = q.filter_by(field_id=field_id)
    scans = q.order_by(CropScan.created_at.desc()).limit(50).all()
    return jsonify({"scans": [s.to_dict() for s in scans]})


@scan_bp.route("/<int:scan_id>", methods=["GET"])
@jwt_required()
def get_scan(scan_id):
    """Get a single scan with image data."""
    uid = uid_from_identity(get_jwt_identity())
    scan = CropScan.query.filter_by(id=scan_id, owner_id=uid).first()
    if not scan:
        return jsonify({"error": "Scan not found"}), 404
    return jsonify({"scan": scan.to_dict(include_image=True)})


@scan_bp.route("/<int:scan_id>/confirm", methods=["POST"])
@jwt_required()
def confirm_scan(scan_id):
    """Farmer confirms or denies the AI's analysis (Part E.3).

    This builds longitudinal crop-health intelligence over time.
    """
    uid = uid_from_identity(get_jwt_identity())
    scan = CropScan.query.filter_by(id=scan_id, owner_id=uid).first()
    if not scan:
        return jsonify({"error": "Scan not found"}), 404

    body = request.get_json(silent=True) or {}
    confirmation = body.get("confirmation")
    if confirmation not in ("confirmed", "denied"):
        return jsonify({"error": "confirmation must be 'confirmed' or 'denied'"}), 400

    scan.farmer_confirmation = confirmation
    scan.farmer_note = body.get("note")
    if confirmation == "confirmed":
        scan.status = "confirmed"
    else:
        scan.status = "denied"
    db.session.commit()
    return jsonify({"scan": scan.to_dict()})


@scan_bp.route("/<int:scan_id>/follow-up", methods=["POST"])
@jwt_required()
def follow_up_scan(scan_id):
    """Record the follow-up result after the recommended action was taken (Part E.3)."""
    uid = uid_from_identity(get_jwt_identity())
    scan = CropScan.query.filter_by(id=scan_id, owner_id=uid).first()
    if not scan:
        return jsonify({"error": "Scan not found"}), 404

    body = request.get_json(silent=True) or {}
    result = body.get("result")
    if not result:
        return jsonify({"error": "result is required"}), 400

    scan.follow_up_result = result
    scan.status = "followed_up"
    db.session.commit()
    return jsonify({"scan": scan.to_dict()})
