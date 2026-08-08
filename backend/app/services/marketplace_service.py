"""Marketplace service — product CRUD, search/filter, order lifecycle, reviews.

Spec Part I.2: AI filters by crop, soil, location, season, budget, farm size,
company availability. Trust layer: seller ratings/reviews, UPI payment, order
tracking (Placed→Confirmed→Shipped→Delivered), return/dispute flow, Verified
Seller badge.

For agricultural chemicals: only legally required safety and usage information
is stored/displayed — never unsafe AI-generated dosing instructions (Part K.3).
"""

from datetime import datetime, timezone

from app.extensions import db
from app.models.marketplace import (
    ORDER_STATUSES,
    Inventory,
    Order,
    OrderItem,
    Product,
    ProductReview,
)


def search_products(category=None, crop=None, region=None, query=None, company_id=None,
                    verified_only=False, page=1, per_page=20):
    """Browse products with filters. Returns (items, total)."""
    q = Product.query.filter_by(active=True)
    if category:
        q = q.filter(Product.category == category)
    if company_id:
        q = q.filter(Product.company_id == company_id)
    if crop:
        # crops_supported is JSON array — use LIKE for SQLite/Postgres compatibility
        q = q.filter(Product.crops_supported.like(f'%"{crop}"%'))
    if region:
        q = q.filter(Product.recommended_regions.like(f'%"{region}"%'))
    if query:
        q = q.filter(Product.name.ilike(f"%{query}%"))
    if verified_only:
        q = q.join(Product.company).filter_by(verified=True)

    total = q.count()
    items = q.order_by(Product.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    return items, total


def get_product(product_id):
    return db.session.get(Product, product_id)


def create_product(company_id, data):
    """Create a product + initial inventory for a company."""
    product = Product(
        company_id=company_id,
        name=data["name"],
        category=data["category"],
        manufacturer=data.get("manufacturer"),
        description=data.get("description"),
        crops_supported=data.get("crops_supported", []),
        recommended_regions=data.get("recommended_regions", []),
        price=data["price"],
        pack_sizes=data.get("pack_sizes", []),
        usage_instructions=data.get("usage_instructions"),
        safety_info=data.get("safety_info"),
        certifications=data.get("certifications", []),
        images=data.get("images", []),
    )
    db.session.add(product)
    db.session.flush()  # get ID for inventory

    inv_data = data.get("inventory")
    if inv_data is not None:
        inv = Inventory(
            product_id=product.id,
            quantity=inv_data.get("quantity", 0),
            unit=inv_data.get("unit"),
            warehouse_location=inv_data.get("warehouse_location"),
            last_restocked=datetime.now(timezone.utc) if inv_data.get("quantity", 0) > 0 else None,
        )
        db.session.add(inv)
    db.session.commit()
    return product


def update_product(product, data):
    for field in ("name", "category", "manufacturer", "description", "price",
                  "usage_instructions", "safety_info"):
        if field in data:
            setattr(product, field, data[field])
    if "crops_supported" in data:
        product.crops_supported = data["crops_supported"]
    if "recommended_regions" in data:
        product.recommended_regions = data["recommended_regions"]
    if "pack_sizes" in data:
        product.pack_sizes = data["pack_sizes"]
    if "certifications" in data:
        product.certifications = data["certifications"]
    if "images" in data:
        product.images = data["images"]
    if "active" in data:
        product.active = data["active"]
    db.session.commit()
    return product


def update_inventory(product, data):
    inv = product.inventory
    if not inv:
        inv = Inventory(product_id=product.id)
        db.session.add(inv)
    if "quantity" in data:
        if data["quantity"] > (inv.quantity or 0):
            inv.last_restocked = datetime.now(timezone.utc)
        inv.quantity = data["quantity"]
    if "unit" in data:
        inv.unit = data["unit"]
    if "warehouse_location" in data:
        inv.warehouse_location = data["warehouse_location"]
    db.session.commit()
    return inv


def place_order(farmer_id, items, company_id, shipping_address=None, payment_method="upi", notes=None):
    """Create an order. items = [{product_id, quantity, unit?}].
    Validates stock, computes totals, decrements inventory, sets payment_status=pending.
    """
    total = 0.0
    order_items = []
    for item in items:
        product = db.session.get(Product, item["product_id"])
        if not product or not product.active:
            raise ValueError(f"Product {item.get('product_id')} not available")
        if product.company_id != company_id:
            raise ValueError(f"Product {item.get('product_id')} belongs to a different company")
        qty = float(item["quantity"])
        if product.inventory and product.inventory.quantity < qty:
            raise ValueError(f"Insufficient stock for {product.name}")
        unit_price = product.price
        total += qty * unit_price
        order_items.append(OrderItem(
            product_id=product.id,
            product_name=product.name,
            quantity=qty,
            unit=item.get("unit") or (product.inventory.unit if product.inventory else None),
            unit_price=unit_price,
        ))
        # Decrement inventory
        if product.inventory:
            product.inventory.quantity -= qty

    order = Order(
        farmer_id=farmer_id,
        company_id=company_id,
        status="placed",
        payment_method=payment_method,
        payment_status="pending",
        total_amount=round(total, 2),
        shipping_address=shipping_address,
        notes=notes,
    )
    db.session.add(order)
    db.session.flush()
    for oi in order_items:
        oi.order_id = order.id
        db.session.add(oi)
    db.session.commit()
    return order


def advance_order_status(order, new_status):
    """Order lifecycle: placed → confirmed → shipped → delivered.
    Cancellation allowed from placed/confirmed.
    """
    valid_transitions = {
        "placed": ("confirmed", "cancelled"),
        "confirmed": ("shipped", "cancelled"),
        "shipped": ("delivered",),
        "delivered": (),
        "cancelled": (),
    }
    allowed = valid_transitions.get(order.status, ())
    if new_status not in allowed:
        raise ValueError(f"Cannot transition order from '{order.status}' to '{new_status}'")
    order.status = new_status
    if new_status == "delivered":
        order.payment_status = "paid"
    db.session.commit()
    return order


def dispute_order(order, reason=None):
    """Farmer initiates a dispute / return for defective inputs."""
    order.payment_status = "disputed"
    if reason:
        order.notes = (order.notes or "") + f"\n[DISPUTE] {reason}"
    db.session.commit()
    return order


def add_review(product_id, farmer_id, rating, review_text=None):
    if not 1 <= rating <= 5:
        raise ValueError("Rating must be 1-5")
    existing = ProductReview.query.filter_by(product_id=product_id, farmer_id=farmer_id).first()
    if existing:
        existing.rating = rating
        existing.review_text = review_text
    else:
        existing = ProductReview(
            product_id=product_id, farmer_id=farmer_id,
            rating=rating, review_text=review_text,
        )
        db.session.add(existing)
    db.session.commit()
    return existing
