from datetime import datetime, timezone

from app.extensions import db


class Farm(db.Model):
    __tablename__ = "farms"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    name = db.Column(db.String(180), nullable=False)
    total_area_acres = db.Column(db.Float, nullable=True)
    ownership_type = db.Column(db.String(60), nullable=True)  # owned / leased / shared
    farming_method = db.Column(db.String(60), nullable=True)  # conventional / organic / etc.
    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    fields = db.relationship(
        "Field", backref="farm", cascade="all, delete-orphan", lazy="select"
    )

    def to_dict(self, include_fields=False):
        data = {
            "id": self.id,
            "owner_id": self.owner_id,
            "name": self.name,
            "total_area_acres": self.total_area_acres,
            "ownership_type": self.ownership_type,
            "farming_method": self.farming_method,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_fields:
            data["fields"] = [f.to_dict(include_crops=True) for f in self.fields]
        return data


class Field(db.Model):
    __tablename__ = "fields"

    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id"), nullable=False, index=True)

    name = db.Column(db.String(180), nullable=False)
    area_acres = db.Column(db.Float, nullable=True)
    boundary_geojson = db.Column(db.Text, nullable=True)  # GeoJSON string of polygon
    soil_type = db.Column(db.String(80), nullable=True)
    irrigation_type = db.Column(db.String(80), nullable=True)
    water_source = db.Column(db.String(80), nullable=True)
    elevation_m = db.Column(db.Float, nullable=True)
    previous_crop = db.Column(db.String(80), nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    crop_assignments = db.relationship(
        "CropAssignment", backref="field", cascade="all, delete-orphan", lazy="select"
    )

    def to_dict(self, include_crops=False):
        data = {
            "id": self.id,
            "farm_id": self.farm_id,
            "name": self.name,
            "area_acres": self.area_acres,
            "boundary_geojson": self.boundary_geojson,
            "soil_type": self.soil_type,
            "irrigation_type": self.irrigation_type,
            "water_source": self.water_source,
            "elevation_m": self.elevation_m,
            "previous_crop": self.previous_crop,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_crops:
            data["crop_assignments"] = [c.to_dict() for c in self.crop_assignments]
        return data


class CropAssignment(db.Model):
    """A crop placed on a field for a cycle."""
    __tablename__ = "crop_assignments"

    id = db.Column(db.Integer, primary_key=True)
    field_id = db.Column(db.Integer, db.ForeignKey("fields.id"), nullable=False, index=True)

    crop_name = db.Column(db.String(80), nullable=False)
    variety = db.Column(db.String(80), nullable=True)
    season = db.Column(db.String(20), nullable=True)  # kharif / rabi / zaid / summer
    status = db.Column(db.String(20), default="planning", nullable=False)
    # planning -> planted -> growing -> harvested -> sold -> reviewed
    planted_at = db.Column(db.DateTime, nullable=True)
    expected_harvest_at = db.Column(db.DateTime, nullable=True)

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
            "field_id": self.field_id,
            "crop_name": self.crop_name,
            "variety": self.variety,
            "season": self.season,
            "status": self.status,
            "planted_at": self.planted_at.isoformat() if self.planted_at else None,
            "expected_harvest_at": self.expected_harvest_at.isoformat() if self.expected_harvest_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
