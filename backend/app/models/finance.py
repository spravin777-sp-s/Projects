from datetime import datetime, timezone

from app.extensions import db

EXPENSE_CATEGORIES = [
    "seeds", "fertilizer", "crop_protection", "labor",
    "machinery", "irrigation", "transportation", "other",
]


class Budget(db.Model):
    """Annual farming budget for a farmer (or per-farm)."""

    __tablename__ = "budgets"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id"), nullable=True)

    year = db.Column(db.Integer, nullable=False)
    total_budget = db.Column(db.Float, nullable=False, default=0)
    expected_income = db.Column(db.Float, nullable=True)
    expected_expenses = db.Column(db.Float, nullable=True)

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
            "owner_id": self.owner_id,
            "farm_id": self.farm_id,
            "year": self.year,
            "total_budget": self.total_budget,
            "expected_income": self.expected_income,
            "expected_expenses": self.expected_expenses,
        }


class Expense(db.Model):
    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id"), nullable=True, index=True)
    field_id = db.Column(db.Integer, db.ForeignKey("fields.id"), nullable=True)
    crop_assignment_id = db.Column(db.Integer, db.ForeignKey("crop_assignments.id"), nullable=True)

    category = db.Column(db.String(40), nullable=False, default="other", index=True)
    description = db.Column(db.String(255), nullable=True)
    amount = db.Column(db.Float, nullable=False)
    spent_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "owner_id": self.owner_id,
            "farm_id": self.farm_id,
            "field_id": self.field_id,
            "crop_assignment_id": self.crop_assignment_id,
            "category": self.category,
            "description": self.description,
            "amount": self.amount,
            "spent_at": self.spent_at.isoformat() if self.spent_at else None,
        }


class Income(db.Model):
    __tablename__ = "income"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id"), nullable=True, index=True)
    field_id = db.Column(db.Integer, db.ForeignKey("fields.id"), nullable=True)
    crop_assignment_id = db.Column(db.Integer, db.ForeignKey("crop_assignments.id"), nullable=True)

    source = db.Column(db.String(120), nullable=True)
    description = db.Column(db.String(255), nullable=True)
    amount = db.Column(db.Float, nullable=False)
    received_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "owner_id": self.owner_id,
            "farm_id": self.farm_id,
            "field_id": self.field_id,
            "crop_assignment_id": self.crop_assignment_id,
            "source": self.source,
            "description": self.description,
            "amount": self.amount,
            "received_at": self.received_at.isoformat() if self.received_at else None,
        }
