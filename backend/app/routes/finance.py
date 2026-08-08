from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import extract, func

from app.extensions import db
from app.models.farm import Farm
from app.models.finance import EXPENSE_CATEGORIES, Budget, Expense, Income
from app.utils.validators import uid_from_identity

finance_bp = Blueprint("finance", __name__)


def _parse_dt(value):
    if not value:
        return None
    try:
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        return None


# ---- Budget ----

@finance_bp.route("/budget", methods=["GET"])
@jwt_required()
def get_budget():
    uid = uid_from_identity(get_jwt_identity())
    year = request.args.get("year", datetime.now(timezone.utc).year, type=int)
    budget = Budget.query.filter_by(owner_id=uid, year=year).first()
    return jsonify({"budget": budget.to_dict() if budget else None})


@finance_bp.route("/budget", methods=["POST", "PUT"])
@jwt_required()
def set_budget():
    uid = uid_from_identity(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    year = data.get("year", datetime.now(timezone.utc).year)
    farm_id = data.get("farm_id")

    budget = Budget.query.filter_by(owner_id=uid, year=year).first()
    if not budget:
        budget = Budget(owner_id=uid, year=year, farm_id=farm_id)
        db.session.add(budget)

    if "total_budget" in data:
        budget.total_budget = float(data["total_budget"] or 0)
    if "expected_income" in data and data["expected_income"] is not None:
        budget.expected_income = float(data["expected_income"])
    if "expected_expenses" in data and data["expected_expenses"] is not None:
        budget.expected_expenses = float(data["expected_expenses"])
    if "farm_id" in data:
        budget.farm_id = data["farm_id"]

    db.session.commit()
    return jsonify({"budget": budget.to_dict()})


# ---- Expenses ----

@finance_bp.route("/expenses", methods=["GET"])
@jwt_required()
def list_expenses():
    uid = uid_from_identity(get_jwt_identity())
    farm_id = request.args.get("farm_id", type=int)
    q = Expense.query.filter_by(owner_id=uid)
    if farm_id:
        q = q.filter_by(farm_id=farm_id)
    expenses = q.order_by(Expense.spent_at.desc()).all()
    return jsonify({"expenses": [e.to_dict() for e in expenses]})


@finance_bp.route("/expenses", methods=["POST"])
@jwt_required()
def create_expense():
    uid = uid_from_identity(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    amount = data.get("amount")
    if amount is None or float(amount) < 0:
        return jsonify({"error": "amount is required and must be >= 0"}), 400

    category = (data.get("category") or "other").lower()
    if category not in EXPENSE_CATEGORIES:
        category = "other"

    expense = Expense(
        owner_id=uid,
        amount=float(amount),
        category=category,
        description=data.get("description"),
        farm_id=data.get("farm_id"),
        field_id=data.get("field_id"),
        crop_assignment_id=data.get("crop_assignment_id"),
        spent_at=_parse_dt(data.get("spent_at")) or datetime.now(timezone.utc),
    )
    db.session.add(expense)
    db.session.commit()
    return jsonify({"expense": expense.to_dict()}), 201


@finance_bp.route("/expenses/<int:expense_id>", methods=["DELETE"])
@jwt_required()
def delete_expense(expense_id):
    uid = uid_from_identity(get_jwt_identity())
    expense = Expense.query.filter_by(id=expense_id, owner_id=uid).first()
    if not expense:
        return jsonify({"error": "Expense not found"}), 404
    db.session.delete(expense)
    db.session.commit()
    return jsonify({"deleted": True, "id": expense_id})


# ---- Income ----

@finance_bp.route("/income", methods=["GET"])
@jwt_required()
def list_income():
    uid = uid_from_identity(get_jwt_identity())
    farm_id = request.args.get("farm_id", type=int)
    q = Income.query.filter_by(owner_id=uid)
    if farm_id:
        q = q.filter_by(farm_id=farm_id)
    entries = q.order_by(Income.received_at.desc()).all()
    return jsonify({"income": [i.to_dict() for i in entries]})


@finance_bp.route("/income", methods=["POST"])
@jwt_required()
def create_income():
    uid = uid_from_identity(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    amount = data.get("amount")
    if amount is None or float(amount) < 0:
        return jsonify({"error": "amount is required and must be >= 0"}), 400

    income = Income(
        owner_id=uid,
        amount=float(amount),
        source=data.get("source"),
        description=data.get("description"),
        farm_id=data.get("farm_id"),
        field_id=data.get("field_id"),
        crop_assignment_id=data.get("crop_assignment_id"),
        received_at=_parse_dt(data.get("received_at")) or datetime.now(timezone.utc),
    )
    db.session.add(income)
    db.session.commit()
    return jsonify({"income": income.to_dict()}), 201


@finance_bp.route("/income/<int:income_id>", methods=["DELETE"])
@jwt_required()
def delete_income(income_id):
    uid = uid_from_identity(get_jwt_identity())
    income = Income.query.filter_by(id=income_id, owner_id=uid).first()
    if not income:
        return jsonify({"error": "Income record not found"}), 404
    db.session.delete(income)
    db.session.commit()
    return jsonify({"deleted": True, "id": income_id})


# ---- Summary ----

@finance_bp.route("/summary", methods=["GET"])
@jwt_required()
def finance_summary():
    uid = uid_from_identity(get_jwt_identity())
    year = request.args.get("year", datetime.now(timezone.utc).year, type=int)

    budget = Budget.query.filter_by(owner_id=uid, year=year).first()

    total_expenses = db.session.query(
        func.coalesce(func.sum(Expense.amount), 0)
    ).filter_by(owner_id=uid).scalar() or 0

    total_income = db.session.query(
        func.coalesce(func.sum(Income.amount), 0)
    ).filter_by(owner_id=uid).scalar() or 0

    # Expenses by category
    by_category = db.session.query(
        Expense.category, func.coalesce(func.sum(Expense.amount), 0)
    ).filter_by(owner_id=uid).group_by(Expense.category).all()
    expenses_by_category = {cat: float(amt) for cat, amt in by_category}

    # Expenses by farm
    by_farm = db.session.query(
        Expense.farm_id, func.coalesce(func.sum(Expense.amount), 0)
    ).filter_by(owner_id=uid).group_by(Expense.farm_id).all()
    expenses_by_farm = {fid: float(amt) for fid, amt in by_farm if fid}

    total_budget = budget.total_budget if budget else 0
    remaining = total_budget - total_expenses
    profit = total_income - total_expenses

    return jsonify({
        "year": year,
        "budget": budget.to_dict() if budget else None,
        "total_budget": float(total_budget),
        "total_expenses": float(total_expenses),
        "total_income": float(total_income),
        "remaining": float(remaining),
        "profit": float(profit),
        "roi_pct": round((profit / total_expenses) * 100, 1) if total_expenses > 0 else 0,
        "expenses_by_category": expenses_by_category,
        "expenses_by_farm": expenses_by_farm,
    })
