"""Regional Pest & Disease Network models (spec Part E.4).

Every crop scan is a data point. Opted-in, anonymized, and aggregated across
nearby farms, scan data surfaces outbreak clusters before an individual farmer
would notice one on their own field.

Security (Part N.4): individual farm identity is NEVER exposed to other
farmers. Only aggregated pattern data (counts, crop, symptom, centroid region)
is surfaced. The source scan → report pipeline strips farmer identity at
aggregation time.
"""

from datetime import datetime, timezone

from app.extensions import db

ALERT_PRIORITIES = ("low", "medium", "high", "critical")


class RegionalPestReport(db.Model):
    """An aggregated regional pest/disease alert, derived from scan data.

    Built by aggregating opted-in scans within a radius and time window. No
    farmer-identifying data is stored here — only counts and a region label.
    """
    __tablename__ = "regional_pest_reports"

    id = db.Column(db.Integer, primary_key=True)
    crop_name = db.Column(db.String(80), nullable=False, index=True)
    detected_issue = db.Column(db.String(100), nullable=False, index=True)
    issue_description = db.Column(db.Text, nullable=True)

    # Aggregated geography — never precise farm locations
    region_label = db.Column(db.String(120), nullable=True)   # district-level
    centroid_lat = db.Column(db.Float, nullable=True)
    centroid_lng = db.Column(db.Float, nullable=True)
    radius_km = db.Column(db.Float, nullable=False, default=12.0)

    # Aggregated counts — no farmer identity
    affected_farm_count = db.Column(db.Integer, nullable=False, default=0)
    total_scans = db.Column(db.Integer, nullable=False, default=0)

    priority = db.Column(db.String(10), nullable=False, default="medium", index=True)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)  # active / resolved

    window_start = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    window_end = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "crop_name": self.crop_name,
            "detected_issue": self.detected_issue,
            "issue_description": self.issue_description,
            "region_label": self.region_label,
            "radius_km": self.radius_km,
            "affected_farm_count": self.affected_farm_count,
            "total_scans": self.total_scans,
            "priority": self.priority,
            "status": self.status,
            "window_start": self.window_start.isoformat() if self.window_start else None,
            "window_end": self.window_end.isoformat() if self.window_end else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ScanContribution(db.Model):
    """Links an opted-in scan to the regional aggregation pipeline.

    Tracks which scans have already been folded into which reports, so we don't
    double-count. The scan's farmer_id is stored here ONLY for the farmer's own
    opt-out / withdrawal capability — it is NEVER surfaced in the aggregated
    report. This is the one place farm identity is retained, deliberately, so a
    farmer can withdraw their contribution.
    """
    __tablename__ = "scan_contributions"

    id = db.Column(db.Integer, primary_key=True)
    scan_id = db.Column(db.Integer, db.ForeignKey("crop_scans.id"), nullable=False, index=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    report_id = db.Column(db.Integer, db.ForeignKey("regional_pest_reports.id"), nullable=True, index=True)
    consent_given = db.Column(db.Boolean, nullable=False, default=True)
    contributed_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "scan_id": self.scan_id,
            "farmer_id": self.farmer_id,
            "report_id": self.report_id,
            "consent_given": self.consent_given,
            "contributed_at": self.contributed_at.isoformat() if self.contributed_at else None,
        }
