"""Equipment & Labor Marketplace — farmer-to-farmer (spec Part I.3).

Distinct from the personal Machinery Profile (what you own) and the general
Marketplace (buying from companies). This is farmer-to-farmer rental/sharing.

Security (Part N.4): farmer data is never visible to another farmer. Listings
expose location_label (district-level) for browsing; precise pickup location is
revealed only after a booking is confirmed. Contact happens through the platform
(booking/application), not direct exposure.
"""

from datetime import datetime, timezone

from app.extensions import db

MACHINE_TYPES = (
    "tractor", "harvester", "rotavator", "seeder", "sprayer",
    "irrigation_equipment", "drone", "other",
)

EQUIPMENT_BOOKING_STATUSES = ("requested", "confirmed", "active", "completed", "cancelled")
LABOR_TYPES = ("harvest", "planting", "spraying", "weeding", "other")
LABOR_POST_STATUSES = ("open", "filled", "closed")
LABOR_APPLICATION_STATUSES = ("pending", "accepted", "rejected")


class EquipmentListing(db.Model):
    __tablename__ = "equipment_listings"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    machine_type = db.Column(db.String(40), nullable=False)
    name = db.Column(db.String(180), nullable=False)
    available_for_rent = db.Column(db.Boolean, default=True, nullable=False)
    hourly_rate = db.Column(db.Float, nullable=True)
    daily_rate = db.Column(db.Float, nullable=True)
    deposit = db.Column(db.Float, nullable=True)
    damage_policy = db.Column(db.Text, nullable=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    location_label = db.Column(db.String(120), nullable=True)   # district-level only
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    bookings = db.relationship("EquipmentBooking", back_populates="listing", cascade="all, delete-orphan")

    def to_dict(self, include_owner=False, reveal_location=False):
        d = {
            "id": self.id,
            "owner_id": self.owner_id,
            "machine_type": self.machine_type,
            "name": self.name,
            "available_for_rent": self.available_for_rent,
            "hourly_rate": self.hourly_rate,
            "daily_rate": self.daily_rate,
            "deposit": self.deposit,
            "damage_policy": self.damage_policy,
            "location_label": self.location_label,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        # Precise location only revealed to confirmed booking participants
        if reveal_location:
            d["latitude"] = self.latitude
            d["longitude"] = self.longitude
        return d


class EquipmentBooking(db.Model):
    __tablename__ = "equipment_bookings"

    id = db.Column(db.Integer, primary_key=True)
    listing_id = db.Column(db.Integer, db.ForeignKey("equipment_listings.id"), nullable=False, index=True)
    renter_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    start_date = db.Column(db.DateTime, nullable=False)
    end_date = db.Column(db.DateTime, nullable=False)
    total_cost = db.Column(db.Float, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="requested", index=True)
    deposit_status = db.Column(db.String(20), nullable=False, default="pending")  # pending/paid/refunded
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    listing = db.relationship("EquipmentListing", back_populates="bookings")

    def to_dict(self, include_listing=True, reveal_location=False):
        d = {
            "id": self.id,
            "listing_id": self.listing_id,
            "renter_id": self.renter_id,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "total_cost": self.total_cost,
            "status": self.status,
            "deposit_status": self.deposit_status,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_listing and self.listing:
            d["listing"] = self.listing.to_dict(reveal_location=reveal_location)
        return d


class LaborPost(db.Model):
    __tablename__ = "labor_posts"

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=True)
    labor_type = db.Column(db.String(20), nullable=False)
    headcount = db.Column(db.Integer, nullable=False, default=1)
    pay_rate = db.Column(db.Float, nullable=True)
    pay_unit = db.Column(db.String(20), nullable=True)   # "per_day","per_hour","per_task"
    start_date = db.Column(db.DateTime, nullable=True)
    end_date = db.Column(db.DateTime, nullable=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    location_label = db.Column(db.String(120), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="open", index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    applications = db.relationship("LaborApplication", back_populates="post", cascade="all, delete-orphan")

    def to_dict(self, include_applications=False, is_owner=False):
        d = {
            "id": self.id,
            "farmer_id": self.farmer_id,
            "title": self.title,
            "description": self.description,
            "labor_type": self.labor_type,
            "headcount": self.headcount,
            "pay_rate": self.pay_rate,
            "pay_unit": self.pay_unit,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "location_label": self.location_label,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_applications:
            d["applications"] = [a.to_dict() for a in self.applications]
        return d


class LaborApplication(db.Model):
    __tablename__ = "labor_applications"

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("labor_posts.id"), nullable=False, index=True)
    applicant_name = db.Column(db.String(120), nullable=False)
    applicant_phone = db.Column(db.String(20), nullable=False)
    experience = db.Column(db.Text, nullable=True)
    availability = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    post = db.relationship("LaborPost", back_populates="applications")

    def to_dict(self):
        return {
            "id": self.id,
            "post_id": self.post_id,
            "applicant_name": self.applicant_name,
            "applicant_phone": self.applicant_phone,
            "experience": self.experience,
            "availability": self.availability,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
