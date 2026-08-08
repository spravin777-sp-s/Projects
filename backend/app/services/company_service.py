"""Company service — verification flow + dashboard aggregation (spec Part K).

Verification (Part K.5):
  Application → Business information → Documents → Verification
  → Admin review → Approved → Marketplace access.

The `verified` flag on CompanyProfile gates marketplace access. Only verified
companies can list products; admin approves/rejects applications.
"""

from datetime import datetime, timezone

from app.extensions import db
from app.models.company import CompanyVerification, VERIFICATION_STATUSES
from app.models.marketplace import Order, Product
from app.models.profile import CompanyProfile


def get_company_profile(user_id):
    return CompanyProfile.query.filter_by(user_id=user_id).first()


def submit_verification(company_id, business_info, documents=None):
    """Company submits verification application. Sets status=pending."""
    profile = db.session.get(CompanyProfile, company_id)
    if not profile:
        raise ValueError("Company not found")
    existing = CompanyVerification.query.filter_by(company_id=company_id).first()
    if existing and existing.status in ("pending", "under_review"):
        raise ValueError("Verification already in progress")
    if existing:
        existing.status = "pending"
        existing.business_info = business_info
        existing.documents = documents or []
        existing.submitted_at = datetime.now(timezone.utc)
        existing.reviewed_at = None
        existing.reviewed_by = None
        existing.rejection_reason = None
    else:
        existing = CompanyVerification(
            company_id=company_id,
            status="pending",
            business_info=business_info,
            documents=documents or [],
        )
        db.session.add(existing)
    db.session.commit()
    return existing


def review_verification(verification_id, decision, reviewer_id, rejection_reason=None):
    """Admin approves or rejects. Approval flips CompanyProfile.verified=True."""
    if decision not in ("approved", "rejected"):
        raise ValueError("Decision must be 'approved' or 'rejected'")
    ver = db.session.get(CompanyVerification, verification_id)
    if not ver:
        raise ValueError("Verification application not found")
    if ver.status not in ("pending", "under_review"):
        raise ValueError(f"Cannot review application in '{ver.status}' status")
    ver.status = decision
    ver.reviewed_at = datetime.now(timezone.utc)
    ver.reviewed_by = reviewer_id
    if decision == "rejected":
        ver.rejection_reason = rejection_reason
        profile = db.session.get(CompanyProfile, ver.company_id)
        if profile:
            profile.verified = False
    else:
        profile = db.session.get(CompanyProfile, ver.company_id)
        if profile:
            profile.verified = True
    db.session.commit()
    return ver


def company_dashboard(company_id):
    """Aggregate stats for the Company Portal (spec Part K.1)."""
    products = Product.query.filter_by(company_id=company_id).all()
    product_ids = [p.id for p in products]
    orders = Order.query.filter_by(company_id=company_id).order_by(Order.created_at.desc()).all()
    revenue = sum(o.total_amount for o in orders if o.status == "delivered")
    pending_revenue = sum(o.total_amount for o in orders if o.status in ("placed", "confirmed", "shipped"))
    active_products = sum(1 for p in products if p.active)
    total_stock = sum(p.inventory.quantity for p in products if p.inventory)
    farmers_reached = len({o.farmer_id for o in orders})
    profile = db.session.get(CompanyProfile, company_id)

    return {
        "company": profile.to_dict() if profile else None,
        "verification": profile.verification.to_dict() if profile and profile.verification else None,
        "stats": {
            "total_products": len(products),
            "active_products": active_products,
            "total_orders": len(orders),
            "revenue": round(revenue, 2),
            "pending_revenue": round(pending_revenue, 2),
            "farmers_reached": farmers_reached,
            "total_stock": total_stock,
        },
    }


def list_pending_verifications():
    """For admin: all pending/under_review applications."""
    return CompanyVerification.query.filter(
        CompanyVerification.status.in_(["pending", "under_review"])
    ).order_by(CompanyVerification.submitted_at.desc()).all()
