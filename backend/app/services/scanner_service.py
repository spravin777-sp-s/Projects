"""Scanner service: rule-based crop scan analysis (Part E.3, Part E.4).

No vision model available in dev — analysis is heuristic, based on crop type
and known issue patterns. Always decision support, never a guaranteed diagnosis
per AI Safety (Part N.5).
"""

import hashlib
import logging
import os
from datetime import datetime, timezone

from app.extensions import db
from app.models.scan import CROP_ISSUES, GENERIC_ISSUES, CropScan

logger = logging.getLogger(__name__)

ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


def analyze_scan(owner_id, image_data=None, image_filename=None, image_mime="image/jpeg",
                 crop_name=None, field_id=None, crop_assignment_id=None):
    """Analyze a crop scan upload.

    Rule-based analysis: selects a known issue based on crop type and a
    deterministic hash of the image data (so the same image always yields
    the same result, but different images get variety).

    Returns a saved CropScan object.
    """
    # Determine which issues to consider
    crop_key = (crop_name or "").lower().strip()
    issues = CROP_ISSUES.get(crop_key, GENERIC_ISSUES)

    # Deterministic selection: hash image (or timestamp) to pick an issue
    if image_data:
        selector = int(hashlib.md5(image_data).hexdigest()[:8], 16)
    else:
        selector = int(datetime.now(timezone.utc).strftime("%H%M%S"))

    selected = issues[selector % len(issues)]

    # Health score: healthy = high, issues = moderate
    if selected["issue"] == "healthy":
        health_score = 85.0 + (selector % 15)
    else:
        health_score = 55.0 + (selector % 30)

    # Confidence: add small variation
    confidence = selected["confidence_base"] + (selector % 20) / 100.0
    confidence = min(confidence, 0.95)

    # Priority
    if selected["issue"] == "healthy":
        priority = "low"
    elif confidence >= 0.65:
        priority = "high"
    else:
        priority = "medium"

    scan = CropScan(
        owner_id=owner_id,
        field_id=field_id,
        crop_assignment_id=crop_assignment_id,
        image_filename=image_filename,
        image_data=image_data,
        image_mime=image_mime,
        crop_name=crop_name,
        health_score=round(health_score, 1),
        detected_issue=selected["issue"],
        issue_description=selected["description"],
        confidence=round(confidence, 2),
        recommended_action=selected["action"],
        priority=priority,
        status="analyzed",
        is_ai=False,
    )
    db.session.add(scan)
    db.session.commit()
    return scan


def validate_image(image_data, mime_type):
    """Validate an uploaded image. Returns (is_valid, error_message)."""
    if mime_type and mime_type not in ALLOWED_MIME:
        return False, f"Unsupported image type: {mime_type}. Allowed: JPEG, PNG, WebP."
    if image_data and len(image_data) > MAX_IMAGE_BYTES:
        return False, f"Image too large. Maximum size is {MAX_IMAGE_BYTES // (1024*1024)} MB."
    return True, None
