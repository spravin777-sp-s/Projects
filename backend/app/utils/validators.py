import re

PHONE_RE = re.compile(r"^\+?[0-9]{7,15}$")


def validate_phone(phone):
    if not phone or not PHONE_RE.match(phone.strip()):
        return False
    return True


def validate_password(password):
    if not password or len(password) < 6:
        return False
    return True


def uid_from_identity(identity):
    """JWT identity is stored as a string; convert back to int."""
    try:
        return int(identity)
    except (TypeError, ValueError):
        return None

