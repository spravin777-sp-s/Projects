"""Marketplace models — products, inventory, orders, reviews (spec Part I.2, K.3)."""

import enum
from datetime import datetime, timezone

from app.extensions import db

PRODUCT_CATEGORIES = (
    "seeds",
    "fertilizers",
    "crop_protection",
    "machinery",
    "irrigation",
    "tools",
    "soil_products",
    "services",
)

ORDER_STATUSES = ("placed", "confirmed", "shipped", "delivered", "cancelled")
PAYMENT_STATUSES = ("pending", "paid", "refunded", "disputed")


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("company_profiles.id"), nullable=False, index=True)
    name = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(40), nullable=False, index=True)
    manufacturer = db.Column(db.String(180), nullable=True)
    description = db.Column(db.Text, nullable=True)
    crops_supported = db.Column(db.JSON, nullable=True)   # ["tomato","wheat", ...]
    recommended_regions = db.Column(db.JSON, nullable=True)
    price = db.Column(db.Float, nullable=False)
    pack_sizes = db.Column(db.JSON, nullable=True)        # ["1kg","5kg","25kg"]
    usage_instructions = db.Column(db.Text, nullable=True)
    safety_info = db.Column(db.Text, nullable=True)        # legally required for ag chemicals
    certifications = db.Column(db.JSON, nullable=True)
    images = db.Column(db.JSON, nullable=True)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    company = db.relationship("CompanyProfile", backref=db.backref("products", lazy=True))
    inventory = db.relationship("Inventory", uselist=False, back_populates="product", cascade="all, delete-orphan")
    reviews = db.relationship("ProductReview", back_populates="product", cascade="all, delete-orphan")

    def to_dict(self, include_inventory=False, include_company=False):
        d = {
            "id": self.id,
            "company_id": self.company_id,
            "name": self.name,
            "category": self.category,
            "manufacturer": self.manufacturer,
            "description": self.description,
            "crops_supported": self.crops_supported or [],
            "recommended_regions": self.recommended_regions or [],
            "price": self.price,
            "pack_sizes": self.pack_sizes or [],
            "usage_instructions": self.usage_instructions,
            "safety_info": self.safety_info,
            "certifications": self.certifications or [],
            "images": self.images or [],
            "active": self.active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_inventory and self.inventory:
            d["inventory"] = self.inventory.to_dict()
        elif include_inventory:
            d["inventory"] = None
        if include_company and self.company:
            d["company"] = self.company.to_dict()
            d["company"]["verified"] = self.company.verified
        # Aggregate rating
        if self.reviews:
            avg = sum(r.rating for r in self.reviews) / len(self.reviews)
            d["avg_rating"] = round(avg, 1)
            d["review_count"] = len(self.reviews)
        else:
            d["avg_rating"] = None
            d["review_count"] = 0
        return d


class Inventory(db.Model):
    __tablename__ = "inventory"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False, unique=True, index=True)
    quantity = db.Column(db.Float, nullable=False, default=0)
    unit = db.Column(db.String(20), nullable=True)
    warehouse_location = db.Column(db.String(120), nullable=True)
    last_restocked = db.Column(db.DateTime, nullable=True)

    product = db.relationship("Product", back_populates="inventory")

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "quantity": self.quantity,
            "unit": self.unit,
            "warehouse_location": self.warehouse_location,
            "last_restocked": self.last_restocked.isoformat() if self.last_restocked else None,
        }


class Order(db.Model):
    __tablename__ = "orders"

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    company_id = db.Column(db.Integer, db.ForeignKey("company_profiles.id"), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="placed", index=True)
    payment_method = db.Column(db.String(40), nullable=True)   # UPI default
    payment_status = db.Column(db.String(20), nullable=False, default="pending")
    total_amount = db.Column(db.Float, nullable=False, default=0)
    shipping_address = db.Column(db.Text, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    items = db.relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

    def to_dict(self, include_items=True):
        d = {
            "id": self.id,
            "farmer_id": self.farmer_id,
            "company_id": self.company_id,
            "status": self.status,
            "payment_method": self.payment_method,
            "payment_status": self.payment_status,
            "total_amount": self.total_amount,
            "shipping_address": self.shipping_address,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_items:
            d["items"] = [i.to_dict() for i in self.items]
        return d


class OrderItem(db.Model):
    __tablename__ = "order_items"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    product_name = db.Column(db.String(180), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(20), nullable=True)
    unit_price = db.Column(db.Float, nullable=False)

    order = db.relationship("Order", back_populates="items")

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "unit": self.unit,
            "unit_price": self.unit_price,
            "line_total": round((self.quantity or 0) * (self.unit_price or 0), 2),
        }


class ProductReview(db.Model):
    __tablename__ = "product_reviews"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False, index=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)   # 1-5
    review_text = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    product = db.relationship("Product", back_populates="reviews")

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "farmer_id": self.farmer_id,
            "rating": self.rating,
            "review_text": self.review_text,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
