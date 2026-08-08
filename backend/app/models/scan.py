"""Crop Scanner models: stores scan uploads and AI analysis (Part E.3).

Rule-based analysis (no vision model available in dev). Always decision support,
never a guaranteed diagnosis — per AI Safety (Part N.5).
"""

from datetime import datetime, timezone

from app.extensions import db

SCAN_STATUSES = ("analyzed", "confirmed", "denied", "followed_up")

# Known crop issues for rule-based analysis (common Indian crops)
CROP_ISSUES = {
    "tomato": [
        {"issue": "leaf_curl", "description": "Leaf curl virus", "confidence_base": 0.6, "action": "Inspect for whiteflies; remove affected plants; consult agronomist if spreading"},
        {"issue": "nitrogen_deficiency", "description": "Nitrogen deficiency (yellowing lower leaves)", "confidence_base": 0.5, "action": "Inspect leaves and soil before applying fertilizer"},
        {"issue": "early_blight", "description": "Early blight (dark spots on lower leaves)", "confidence_base": 0.45, "action": "Remove affected leaves; consider copper-based fungicide if severe"},
    ],
    "corn": [
        {"issue": "fall_armyworm", "description": "Fall armyworm damage (ragged feeding on leaves)", "confidence_base": 0.55, "action": "Inspect whorl for larvae; use pheromone traps; consult KVK if widespread"},
        {"issue": "nitrogen_deficiency", "description": "Nitrogen deficiency (V-shaped yellowing on leaf tips)", "confidence_base": 0.5, "action": "Apply nitrogen fertilizer; check soil nitrogen levels"},
    ],
    "apple": [
        {"issue": "apple_scab", "description": "Apple scab (olive-green spots on leaves)", "confidence_base": 0.5, "action": "Remove fallen leaves; consider fungicide application if detected early"},
        {"issue": "powdery_mildew", "description": "Powdery mildew (white fungal growth on leaves)", "confidence_base": 0.45, "action": "Improve air circulation; consider sulfur-based treatment"},
    ],
    "cashew": [
        {"issue": "tea_mosquito_bug", "description": "Tea mosquito bug damage (lesions on shoots)", "confidence_base": 0.5, "action": "Monitor population; consider neem-based spray if early stage"},
    ],
    "wheat": [
        {"issue": "rust", "description": "Wheat rust (orange/brown pustules on leaves)", "confidence_base": 0.5, "action": "Remove affected plants; consider resistant varieties next season"},
        {"issue": "aphid", "description": "Aphid infestation (clusters on stems/leaves)", "confidence_base": 0.45, "action": "Monitor; use natural predators or neem spray if severe"},
    ],
    "rice": [
        {"issue": "blast", "description": "Rice blast (diamond-shaped lesions on leaves)", "confidence_base": 0.5, "action": "Reduce nitrogen fertilizer; consider fungicide if detected early"},
        {"issue": "bph", "description": "Brown planthopper (hopper burn at base)", "confidence_base": 0.45, "action": "Monitor; avoid excessive nitrogen; consult KVK if severe"},
    ],
}

GENERIC_ISSUES = [
    {"issue": "water_stress", "description": "Water stress (wilting or dry leaf edges)", "confidence_base": 0.4, "action": "Check irrigation schedule; verify water source is adequate"},
    {"issue": "nutrient_deficiency", "description": "Possible nutrient deficiency (discoloration)", "confidence_base": 0.35, "action": "Conduct soil test; inspect leaves for specific deficiency patterns"},
    {"issue": "pest_damage", "description": "Possible pest damage (feeding marks)", "confidence_base": 0.3, "action": "Inspect undersides of leaves; consult agronomist if symptoms persist"},
    {"issue": "healthy", "description": "No obvious issues detected", "confidence_base": 0.7, "action": "Continue regular monitoring and daily photo uploads"},
]


class CropScan(db.Model):
    """A crop scan: photo upload + AI analysis + farmer confirmation + follow-up (Part E.3)."""

    __tablename__ = "crop_scans"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    field_id = db.Column(db.Integer, db.ForeignKey("fields.id"), nullable=True, index=True)
    crop_assignment_id = db.Column(db.Integer, db.ForeignKey("crop_assignments.id"), nullable=True)

    # Image storage
    image_filename = db.Column(db.String(255), nullable=True)
    image_data = db.Column(db.LargeBinary, nullable=True)  # raw bytes stored in DB for simplicity
    image_mime = db.Column(db.String(50), nullable=True, default="image/jpeg")

    # Identified crop (from assignment or farmer input)
    crop_name = db.Column(db.String(80), nullable=True)

    # AI analysis
    health_score = db.Column(db.Float, nullable=True)
    # 0–100
    detected_issue = db.Column(db.String(100), nullable=True)
    issue_description = db.Column(db.Text, nullable=True)
    confidence = db.Column(db.Float, nullable=True)
    recommended_action = db.Column(db.Text, nullable=True)
    priority = db.Column(db.String(10), nullable=True)
    # low / medium / high

    status = db.Column(db.String(20), nullable=False, default="analyzed", index=True)
    # analyzed → confirmed / denied → followed_up

    farmer_confirmation = db.Column(db.String(20), nullable=True)
    # confirmed / denied (did the farmer agree with the AI's diagnosis?)
    farmer_note = db.Column(db.Text, nullable=True)

    follow_up_result = db.Column(db.Text, nullable=True)
    # what happened after the recommended action was taken

    is_ai = db.Column(db.Boolean, default=False, nullable=False)
    # True if LLM-based analysis, False if rule-based

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def to_dict(self, include_image=False):
        data = {
            "id": self.id,
            "owner_id": self.owner_id,
            "field_id": self.field_id,
            "crop_assignment_id": self.crop_assignment_id,
            "crop_name": self.crop_name,
            "health_score": self.health_score,
            "detected_issue": self.detected_issue,
            "issue_description": self.issue_description,
            "confidence": self.confidence,
            "recommended_action": self.recommended_action,
            "priority": self.priority,
            "status": self.status,
            "farmer_confirmation": self.farmer_confirmation,
            "farmer_note": self.farmer_note,
            "follow_up_result": self.follow_up_result,
            "is_ai": self.is_ai,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_image and self.image_data:
            import base64
            data["image_base64"] = base64.b64encode(self.image_data).decode("ascii")
        return data
