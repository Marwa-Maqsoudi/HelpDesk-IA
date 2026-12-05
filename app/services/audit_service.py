"""Administrative audit, with typed and allow-listed metadata."""
from datetime import datetime, timezone

from app.models.administration import AuditEvent


REASONS = ("administrative_review", "compliance_resolved", "operations_restored")
ROLES = ("owner", "admin", "member")
PLANS = ("free", "pro")
ACTIONS = {
    "organization_request_approved": ("organization_request", {}),
    "organization_request_rejected": ("organization_request", {}),
    "organization_activated": ("organization", {"reason_code": REASONS}),
    "organization_deactivated": ("organization", {}),
    "organization_updated": ("organization", {}),
    "account_activated": ("user", {}),
    "account_deactivated": ("user", {"mode": ("voluntary", "administrative")}),
    "account_invitation_reactivation_blocked": ("user", {}),
    "account_profile_updated": ("user", {}),
    "account_created": ("user", {}),
    "membership_added": ("membership", {"role": ROLES}),
    "membership_deactivated": ("membership", {}),
    "membership_role_changed": ("membership", {"role": ROLES}),
    "ownership_transferred": ("membership", {}),
    "invitation_created": ("invitation", {"role": ROLES}),
    "invitation_revoked": ("invitation", {}),
    "invitation_resent": ("invitation", {}),
    "subscription_activated": ("subscription", {"plan": PLANS}),
    "subscription_renewed": ("subscription", {"plan": PLANS}),
    "subscription_expired": ("subscription", {"plan": PLANS}),
    "subscription_canceled": ("subscription", {"plan": PLANS}),
    "subscription_resumed": ("subscription", {"plan": PLANS}),
    "subscription_compliance_changed": ("subscription", {"category": ("admin", "member", "documents")}),
    "payment_success": ("simulated_payment", {}),
    "payment_failed": ("simulated_payment", {}),
}


def safe_details(action, values):
    return {key: values[key] for key, allowed in ACTIONS.get(action, (None, {}))[1].items()
            if isinstance(values.get(key), str) and values[key] in allowed}


def record_audit(db, action, resource_id, *, actor_id=None, organization_id=None, source=None, details=None):
    resource_type, _ = ACTIONS[action]
    metadata = safe_details(action, details or {})
    if metadata != (details or {}):
        raise ValueError("Invalid audit metadata")
    source_type, source_id = source or (None, None)
    if source_type not in (None, "subscription_history", "simulated_payment"):
        raise ValueError("Invalid audit source")
    row = AuditEvent(action=action, occurred_at=datetime.now(timezone.utc), actor_type="user" if actor_id is not None else "system", actor_id=actor_id,
                     resource_type=resource_type, resource_id=resource_id, organization_id=organization_id,
                     result="success", source_type=source_type, source_id=source_id, details=metadata)
    db.add(row)
    return row
