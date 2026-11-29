import os
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from cryptography.fernet import Fernet
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

FERNET_KEY = os.environ.get("FERNET_KEY")
if not FERNET_KEY:
    raise RuntimeError("FERNET_KEY is missing in environment variables")

cipher = Fernet(FERNET_KEY.encode() if isinstance(FERNET_KEY, str) else FERNET_KEY)


def encrypt_text(value: str | None) -> str | None:
    if not value:
        return None
    return cipher.encrypt(value.strip().encode("utf-8")).decode("utf-8")


def decrypt_text(token: str | None) -> str:
    if not token:
        return ""
    return cipher.decrypt(token.encode("utf-8")).decode("utf-8")


class EmergencyProfile(db.Model):
    tablename = "emergency_profiles"

    id = db.Column(db.Integer, primary_key=True)
    tag_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)

    full_name_enc = db.Column(db.Text, nullable=False)
    birth_date_enc = db.Column(db.Text, nullable=False)
    blood_type_enc = db.Column(db.Text, nullable=False)
    allergies_enc = db.Column(db.Text, nullable=True)
    chronic_conditions_enc = db.Column(db.Text, nullable=True)
    medications_enc = db.Column(db.Text, nullable=True)
    urgent_notes_enc = db.Column(db.Text, nullable=True)

    contact1_name_enc = db.Column(db.Text, nullable=False)
    contact1_relation_enc = db.Column(db.Text, nullable=False)
    contact1_phone_enc = db.Column(db.Text, nullable=False)

    contact2_name_enc = db.Column(db.Text, nullable=True)
    contact2_relation_enc = db.Column(db.Text, nullable=True)
    contact2_phone_enc = db.Column(db.Text, nullable=True)

    edit_pin_hash = db.Column(db.String(255), nullable=False)
    consent_accepted = db.Column(db.Boolean, default=False, nullable=False)
    consent_accepted_at = db.Column(db.DateTime, nullable=True)
    consent_version = db.Column(db.String(20), default="v1.0", nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    def set_pin(self, pin: str) -> None:
        self.edit_pin_hash = generate_password_hash(pin.strip())

    def check_pin(self, pin: str) -> bool:
        if not pin:
            return False
        return check_password_hash(self.edit_pin_hash, pin.strip())

    def to_plain_dict(self) -> dict:
        return {
            "tag_uid": self.tag_uid,
            "full_name": decrypt_text(self.full_name_enc),
            "birth_date": decrypt_text(self.birth_date_enc),
            "blood_type": decrypt_text(self.blood_type_enc),
            "allergies": decrypt_text(self.allergies_enc),
            "chronic_conditions": decrypt_text(self.chronic_conditions_enc),
            "medications": decrypt_text(self.medications_enc),
            "urgent_notes": decrypt_text(self.urgent_notes_enc),
            "contact1_name": decrypt_text(self.contact1_name_enc),
            "contact1_relation": decrypt_text(self.contact1_relation_enc),
            "contact1_phone": decrypt_text(self.contact1_phone_enc),
            "contact2_name": decrypt_text(self.contact2_name_enc),
            "contact2_relation": decrypt_text(self.contact2_relation_enc),
            "contact2_phone": decrypt_text(self.contact2_phone_enc),
            "updated_at": self.updated_at,
        }