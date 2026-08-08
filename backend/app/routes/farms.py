from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.farm import CropAssignment, Farm, Field
from app.utils.validators import uid_from_identity

farms_bp = Blueprint("farms", __name__)


def _owner_farm_or_404(owner_id, farm_id):
    farm = Farm.query.filter_by(id=farm_id, owner_id=owner_id).first()
    return farm


@farms_bp.route("", methods=["GET"])
@jwt_required()
def list_farms():
    uid = uid_from_identity(get_jwt_identity())
    farms = Farm.query.filter_by(owner_id=uid).order_by(Farm.created_at.desc()).all()
    return jsonify({"farms": [f.to_dict(include_fields=True) for f in farms]})


@farms_bp.route("", methods=["POST"])
@jwt_required()
def create_farm():
    uid = uid_from_identity(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name or len(name) < 2:
        return jsonify({"error": "Farm name is required"}), 400

    farm = Farm(
        owner_id=uid,
        name=name,
        total_area_acres=data.get("total_area_acres"),
        ownership_type=data.get("ownership_type"),
        farming_method=data.get("farming_method"),
        notes=data.get("notes"),
    )
    db.session.add(farm)
    db.session.commit()
    return jsonify({"farm": farm.to_dict()}), 201


@farms_bp.route("/<int:farm_id>", methods=["GET"])
@jwt_required()
def get_farm(farm_id):
    uid = uid_from_identity(get_jwt_identity())
    farm = _owner_farm_or_404(uid, farm_id)
    if not farm:
        return jsonify({"error": "Farm not found"}), 404
    return jsonify({"farm": farm.to_dict(include_fields=True)})


@farms_bp.route("/<int:farm_id>", methods=["PUT"])
@jwt_required()
def update_farm(farm_id):
    uid = uid_from_identity(get_jwt_identity())
    farm = _owner_farm_or_404(uid, farm_id)
    if not farm:
        return jsonify({"error": "Farm not found"}), 404
    data = request.get_json(silent=True) or {}

    for field in ("name", "total_area_acres", "ownership_type", "farming_method", "notes"):
        if field in data:
            setattr(farm, field, data[field])
    db.session.commit()
    return jsonify({"farm": farm.to_dict()})


@farms_bp.route("/<int:farm_id>", methods=["DELETE"])
@jwt_required()
def delete_farm(farm_id):
    uid = uid_from_identity(get_jwt_identity())
    farm = _owner_farm_or_404(uid, farm_id)
    if not farm:
        return jsonify({"error": "Farm not found"}), 404
    db.session.delete(farm)
    db.session.commit()
    return jsonify({"deleted": True, "id": farm_id})


# ---- Fields ----

@farms_bp.route("/<int:farm_id>/fields", methods=["POST"])
@jwt_required()
def create_field(farm_id):
    uid = uid_from_identity(get_jwt_identity())
    farm = _owner_farm_or_404(uid, farm_id)
    if not farm:
        return jsonify({"error": "Farm not found"}), 404
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name or len(name) < 2:
        return jsonify({"error": "Field name is required"}), 400

    field = Field(
        farm_id=farm.id,
        name=name,
        area_acres=data.get("area_acres"),
        soil_type=data.get("soil_type"),
        irrigation_type=data.get("irrigation_type"),
        water_source=data.get("water_source"),
        elevation_m=data.get("elevation_m"),
        previous_crop=data.get("previous_crop"),
        boundary_geojson=data.get("boundary_geojson"),
    )
    db.session.add(field)
    db.session.commit()
    return jsonify({"field": field.to_dict(include_crops=True)}), 201


@farms_bp.route("/<int:farm_id>/fields/<int:field_id>", methods=["GET"])
@jwt_required()
def get_field(farm_id, field_id):
    uid = uid_from_identity(get_jwt_identity())
    farm = _owner_farm_or_404(uid, farm_id)
    if not farm:
        return jsonify({"error": "Farm not found"}), 404
    field = Field.query.filter_by(id=field_id, farm_id=farm.id).first()
    if not field:
        return jsonify({"error": "Field not found"}), 404
    return jsonify({"field": field.to_dict(include_crops=True)})


@farms_bp.route("/<int:farm_id>/fields/<int:field_id>", methods=["PUT"])
@jwt_required()
def update_field(farm_id, field_id):
    uid = uid_from_identity(get_jwt_identity())
    farm = _owner_farm_or_404(uid, farm_id)
    if not farm:
        return jsonify({"error": "Farm not found"}), 404
    field = Field.query.filter_by(id=field_id, farm_id=farm.id).first()
    if not field:
        return jsonify({"error": "Field not found"}), 404
    data = request.get_json(silent=True) or {}
    for attr in (
        "name", "area_acres", "soil_type", "irrigation_type",
        "water_source", "elevation_m", "previous_crop", "boundary_geojson",
    ):
        if attr in data:
            setattr(field, attr, data[attr])
    db.session.commit()
    return jsonify({"field": field.to_dict(include_crops=True)})


@farms_bp.route("/<int:farm_id>/fields/<int:field_id>", methods=["DELETE"])
@jwt_required()
def delete_field(farm_id, field_id):
    uid = uid_from_identity(get_jwt_identity())
    farm = _owner_farm_or_404(uid, farm_id)
    if not farm:
        return jsonify({"error": "Farm not found"}), 404
    field = Field.query.filter_by(id=field_id, farm_id=farm.id).first()
    if not field:
        return jsonify({"error": "Field not found"}), 404
    db.session.delete(field)
    db.session.commit()
    return jsonify({"deleted": True, "id": field_id})


# ---- Crop assignments on a field ----

@farms_bp.route("/<int:farm_id>/fields/<int:field_id>/crops", methods=["POST"])
@jwt_required()
def assign_crop(farm_id, field_id):
    uid = uid_from_identity(get_jwt_identity())
    farm = _owner_farm_or_404(uid, farm_id)
    if not farm:
        return jsonify({"error": "Farm not found"}), 404
    field = Field.query.filter_by(id=field_id, farm_id=farm.id).first()
    if not field:
        return jsonify({"error": "Field not found"}), 404
    data = request.get_json(silent=True) or {}
    crop_name = (data.get("crop_name") or "").strip()
    if not crop_name:
        return jsonify({"error": "crop_name is required"}), 400

    assignment = CropAssignment(
        field_id=field.id,
        crop_name=crop_name,
        variety=data.get("variety"),
        season=data.get("season"),
        status=data.get("status", "planning"),
    )
    db.session.add(assignment)
    db.session.commit()
    return jsonify({"crop_assignment": assignment.to_dict()}), 201
