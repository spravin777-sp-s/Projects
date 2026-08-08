"""Equipment & Labor service — farmer-to-farmer rentals and labor posts.

Spec Part I.3. Security: location_label (district-level) exposed for browse;
precise GPS only revealed to confirmed booking participants.
"""

from datetime import datetime, timezone

from app.extensions import db
from app.models.equipment_labor import (
    EQUIPMENT_BOOKING_STATUSES,
    EquipmentBooking,
    EquipmentListing,
    LaborApplication,
    LaborPost,
)


# ---- Equipment ----

def list_equipment(category=None, query=None, available_only=True, owner_id=None):
    """Browse equipment listings. Only shows location_label, never precise GPS."""
    q = EquipmentListing.query
    if available_only:
        q = q.filter_by(available_for_rent=True, status="active")
    if owner_id:
        q = q.filter_by(owner_id=owner_id)
    if category:
        q = q.filter(EquipmentListing.machine_type == category)
    if query:
        q = q.filter(EquipmentListing.name.ilike(f"%{query}%"))
    return q.order_by(EquipmentListing.created_at.desc()).all()


def get_listing(listing_id):
    return db.session.get(EquipmentListing, listing_id)


def create_listing(owner_id, data):
    listing = EquipmentListing(
        owner_id=owner_id,
        machine_type=data["machine_type"],
        name=data["name"],
        available_for_rent=data.get("available_for_rent", True),
        hourly_rate=data.get("hourly_rate"),
        daily_rate=data.get("daily_rate"),
        deposit=data.get("deposit"),
        damage_policy=data.get("damage_policy"),
        latitude=data.get("latitude"),
        longitude=data.get("longitude"),
        location_label=data.get("location_label"),
    )
    db.session.add(listing)
    db.session.commit()
    return listing


def update_listing(listing, data):
    for field in ("name", "machine_type", "available_for_rent", "hourly_rate",
                  "daily_rate", "deposit", "damage_policy", "location_label",
                  "latitude", "longitude", "status"):
        if field in data:
            setattr(listing, field, data[field])
    db.session.commit()
    return listing


def request_booking(listing_id, renter_id, start_date, end_date, notes=None):
    """Renter requests a booking. Owner must confirm."""
    listing = db.session.get(EquipmentListing, listing_id)
    if not listing:
        raise ValueError("Listing not found")
    if not listing.available_for_rent:
        raise ValueError("This equipment is not available for rent")
    if listing.owner_id == renter_id:
        raise ValueError("Cannot rent your own equipment")

    # Compute cost (prefer daily rate, fall back to hourly)
    days = max(1, (end_date - start_date).days + 1)
    if listing.daily_rate:
        cost = days * listing.daily_rate
    elif listing.hourly_rate:
        hours = days * 8
        cost = hours * listing.hourly_rate
    else:
        cost = 0

    booking = EquipmentBooking(
        listing_id=listing_id,
        renter_id=renter_id,
        start_date=start_date,
        end_date=end_date,
        total_cost=round(cost, 2),
        status="requested",
        notes=notes,
    )
    db.session.add(booking)
    db.session.commit()
    return booking


def confirm_booking(booking_id, owner_id):
    """Owner confirms a booking request. Reveals precise location to renter."""
    booking = db.session.get(EquipmentBooking, booking_id)
    if not booking:
        raise ValueError("Booking not found")
    if booking.listing.owner_id != owner_id:
        raise PermissionError("Only the equipment owner can confirm bookings")
    if booking.status != "requested":
        raise ValueError(f"Cannot confirm booking in '{booking.status}' status")
    booking.status = "confirmed"
    db.session.commit()
    return booking


def complete_booking(booking_id, actor_id):
    """Either party marks booking complete."""
    booking = db.session.get(EquipmentBooking, booking_id)
    if not booking:
        raise ValueError("Booking not found")
    if actor_id not in (booking.renter_id, booking.listing.owner_id):
        raise PermissionError("Only booking participants can complete it")
    if booking.status not in ("confirmed", "active"):
        raise ValueError(f"Cannot complete booking in '{booking.status}' status")
    booking.status = "completed"
    db.session.commit()
    return booking


def cancel_booking(booking_id, actor_id):
    booking = db.session.get(EquipmentBooking, booking_id)
    if not booking:
        raise ValueError("Booking not found")
    if actor_id not in (booking.renter_id, booking.listing.owner_id):
        raise PermissionError("Only booking participants can cancel")
    if booking.status not in ("requested", "confirmed"):
        raise ValueError(f"Cannot cancel booking in '{booking.status}' status")
    booking.status = "cancelled"
    db.session.commit()
    return booking


def booking_reveals_location(booking, actor_id):
    """Precise location is revealed only to confirmed-booking participants."""
    return (
        booking.status in ("confirmed", "active", "completed")
        and actor_id in (booking.renter_id, booking.listing.owner_id)
    )


# ---- Labor ----

def list_labor_posts(labor_type=None, query=None, open_only=True, farmer_id=None):
    q = LaborPost.query
    if open_only:
        q = q.filter(LaborPost.status.in_(["open", "filled"]))
    if farmer_id:
        q = q.filter_by(farmer_id=farmer_id)
    if labor_type:
        q = q.filter(LaborPost.labor_type == labor_type)
    if query:
        q = q.filter(LaborPost.title.ilike(f"%{query}%"))
    return q.order_by(LaborPost.created_at.desc()).all()


def get_labor_post(post_id):
    return db.session.get(LaborPost, post_id)


def create_labor_post(farmer_id, data):
    post = LaborPost(
        farmer_id=farmer_id,
        title=data["title"],
        description=data.get("description"),
        labor_type=data["labor_type"],
        headcount=data.get("headcount", 1),
        pay_rate=data.get("pay_rate"),
        pay_unit=data.get("pay_unit"),
        start_date=data.get("start_date"),
        end_date=data.get("end_date"),
        location_label=data.get("location_label"),
    )
    db.session.add(post)
    db.session.commit()
    return post


def apply_to_labor_post(post_id, applicant_name, applicant_phone, experience=None, availability=None):
    post = db.session.get(LaborPost, post_id)
    if not post:
        raise ValueError("Labor post not found")
    if post.status == "closed":
        raise ValueError("This labor post is no longer accepting applications")
    application = LaborApplication(
        post_id=post_id,
        applicant_name=applicant_name,
        applicant_phone=applicant_phone,
        experience=experience,
        availability=availability,
    )
    db.session.add(application)
    db.session.commit()
    return application


def review_application(application_id, decision, owner_id):
    """Owner accepts/rejects a labor application."""
    if decision not in ("accepted", "rejected"):
        raise ValueError("Decision must be 'accepted' or 'rejected'")
    app = db.session.get(LaborApplication, application_id)
    if not app:
        raise ValueError("Application not found")
    if app.post.farmer_id != owner_id:
        raise PermissionError("Only the post owner can review applications")
    app.status = decision
    if decision == "accepted":
        app.post.status = "filled"
    db.session.commit()
    return app
