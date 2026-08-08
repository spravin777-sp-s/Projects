"""Regional Pest & Disease Network service (spec Part E.4).

Every crop scan is a data point. Opted-in, anonymized, and aggregated across
nearby farms, scan data surfaces outbreak clusters before an individual farmer
would notice one on their own field.

Security (Part N.4): individual farm identity is NEVER exposed to other
farmers. The aggregation pipeline strips farmer identity at aggregation time.
ScanContribution retains farmer_id ONLY for opt-out / withdrawal — it is never
surfaced in the aggregated report.
"""

from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models.profile import FarmerProfile
from app.models.regional_alerts import RegionalPestReport, ScanContribution
from app.models.scan import CropScan


def _haversine_km(lat1, lng1, lat2, lng2):
    """Approx distance in km. 0 if either side lacks coords."""
    if None in (lat1, lng1, lat2, lng2):
        return 0
    from math import radians, sin, cos, asin, sqrt
    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlng = radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 2 * r * asin(sqrt(a))


def _scan_location(scan):
    """Get (lat, lng, region_label) for a scan — from its field's farm owner profile."""
    prof = FarmerProfile.query.filter_by(user_id=scan.owner_id).first()
    if prof:
        return prof.latitude, prof.longitude, prof.location_label
    return None, None, None


def list_regional_alerts(farmer_uid=None, crop=None, priority=None):
    """List active regional alerts, optionally filtered and scoped near a farmer."""
    q = RegionalPestReport.query.filter_by(status="active")
    if crop:
        q = q.filter(RegionalPestReport.crop_name == crop)
    if priority:
        q = q.filter(RegionalPestReport.priority == priority)
    alerts = q.order_by(RegionalPestReport.created_at.desc()).all()

    # If a farmer uid is given, sort by proximity (closest first), but never
    # expose other farms' identities — only the aggregated report.
    if farmer_uid is not None:
        prof = FarmerProfile.query.filter_by(user_id=farmer_uid).first()
        if prof and prof.latitude is not None:
            def _dist(report):
                return _haversine_km(prof.latitude, prof.longitude,
                                     report.centroid_lat, report.centroid_lng)
            alerts = sorted(alerts, key=_dist)
    return alerts


def get_alert(report_id):
    return db.session.get(RegionalPestReport, report_id)


def contribute_scan(scan_id, farmer_uid, consent=True):
    """Register a scan's contribution to the regional aggregation pipeline.

    The farmer opts in (default consent=True). The scan's farmer_id is retained
    in ScanContribution ONLY for opt-out/withdrawal — it is never exposed in
    the aggregated report.
    """
    scan = db.session.get(CropScan, scan_id)
    if not scan or scan.owner_id != farmer_uid:
        return None, "scan_not_found"
    if not scan.detected_issue or scan.detected_issue == "healthy":
        return None, "no_issue_detected"

    existing = ScanContribution.query.filter_by(scan_id=scan_id).first()
    if existing:
        existing.consent_given = consent
        db.session.commit()
        return existing, None

    contribution = ScanContribution(
        scan_id=scan_id,
        farmer_id=farmer_uid,
        consent_given=consent,
    )
    db.session.add(contribution)
    db.session.commit()
    return contribution, None


def withdraw_contribution(scan_id, farmer_uid):
    """A farmer withdraws their scan's contribution from the regional network."""
    contribution = ScanContribution.query.filter_by(
        scan_id=scan_id, farmer_id=farmer_uid
    ).first()
    if not contribution:
        return False
    contribution.consent_given = False
    db.session.commit()
    return True


def aggregate_regional_alerts():
    """Build/update regional pest reports from opted-in scans.

    Groups scans by (crop, detected_issue, region_label) within a rolling window,
    counting distinct contributing farms. Farmer identity is stripped at this
    step — only counts and a region label survive into the report.
    """
    window_start = datetime.now(timezone.utc) - timedelta(days=14)

    contributions = (
        ScanContribution.query
        .filter(ScanContribution.consent_given.is_(True))
        .filter(ScanContribution.contributed_at >= window_start)
        .all()
    )

    # Group by (crop, issue, region) — aggregate farm counts (anonymized)
    groups = {}  # key -> {scans, farm_ids:set, lat_sum, lng_sum, count, description}
    for contrib in contributions:
        scan = db.session.get(CropScan, contrib.scan_id)
        if not scan or not scan.detected_issue or scan.detected_issue == "healthy":
            continue
        _, _, region = _scan_location(scan)
        region = region or "Unknown region"
        key = (scan.crop_name or "unknown", scan.detected_issue, region)
        g = groups.setdefault(key, {
            "scans": 0, "farm_ids": set(), "lat_sum": 0.0, "lng_sum": 0.0,
            "coord_count": 0, "description": scan.issue_description,
        })
        g["scans"] += 1
        g["farm_ids"].add(scan.owner_id)
        lat, lng, _ = _scan_location(scan)
        if lat is not None:
            g["lat_sum"] += lat
            g["lng_sum"] += lng
            g["coord_count"] += 1

    created_or_updated = 0
    for (crop, issue, region), data in groups.items():
        # Only create a report if multiple farms affected (network effect threshold)
        farm_count = len(data["farm_ids"])
        if farm_count < 2:
            continue

        # Find an existing active report for this group
        report = RegionalPestReport.query.filter_by(
            crop_name=crop, detected_issue=issue, region_label=region, status="active"
        ).first()

        centroid_lat = (data["lat_sum"] / data["coord_count"]) if data["coord_count"] else None
        centroid_lng = (data["lng_sum"] / data["coord_count"]) if data["coord_count"] else None

        if report:
            report.affected_farm_count = farm_count
            report.total_scans = data["scans"]
            report.centroid_lat = centroid_lat
            report.centroid_lng = centroid_lng
            report.issue_description = data["description"]
            report.priority = _compute_priority(farm_count)
            report.updated_at = datetime.now(timezone.utc)
        else:
            report = RegionalPestReport(
                crop_name=crop,
                detected_issue=issue,
                issue_description=data["description"],
                region_label=region,
                centroid_lat=centroid_lat,
                centroid_lng=centroid_lng,
                radius_km=12.0,
                affected_farm_count=farm_count,
                total_scans=data["scans"],
                priority=_compute_priority(farm_count),
                status="active",
                window_start=window_start,
            )
            db.session.add(report)
            created_or_updated += 1

        # Link contributions to this report
        for contrib in contributions:
            scan = db.session.get(CropScan, contrib.scan_id)
            if (scan and scan.crop_name == crop
                    and scan.detected_issue == issue):
                if not contrib.report_id:
                    contrib.report_id = report.id

    db.session.commit()
    return created_or_updated


def _compute_priority(farm_count):
    if farm_count >= 20:
        return "critical"
    if farm_count >= 10:
        return "high"
    if farm_count >= 4:
        return "medium"
    return "low"
