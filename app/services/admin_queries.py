"""Cursor serialization and defense-in-depth audit projection."""
import base64
import binascii
from datetime import datetime

from app.services.audit_service import safe_details
from app.services.subscription_service import problem, utc


def audit_cursor(row):
    value = f"{utc(row.occurred_at).isoformat()}|{row.id}"
    return base64.urlsafe_b64encode(value.encode("ascii")).decode("ascii").rstrip("=")


def decode_audit_cursor(value):
    try:
        decoded = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True).decode("ascii")
        timestamp, key = decoded.split("|")
        at = datetime.fromisoformat(timestamp)
        number = int(key)
        if at.tzinfo is None or not 1 <= number <= 2147483647:
            raise ValueError()
        return utc(at), number
    except (ValueError, OverflowError, binascii.Error, UnicodeError):
        raise problem("invalid_cursor", "Curseur invalide.", 422) from None


def serialize_audit(row):
    output = {key: getattr(row, key) for key in (
        "id", "actor_type", "actor_id", "action", "resource_type", "resource_id",
        "organization_id", "result", "source_type", "source_id",
    )}
    return {**output, "occurred_at": utc(row.occurred_at), "details": safe_details(row.action, row.details)}
