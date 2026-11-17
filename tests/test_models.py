
from sqlalchemy.orm import configure_mappers

from app.models import (
    Organization,
    User,
    OrganizationMember,
    Ticket,
    OrganizationRequest,
)


def test_models_se_configurent():
    configure_mappers()


def test_noms_des_tables():
    assert Organization.__tablename__ == "organizations"
    assert User.__tablename__ == "users"
    assert OrganizationMember.__tablename__ == "organization_members"
    assert Ticket.__tablename__ == "tickets"
    assert OrganizationRequest.__tablename__ == "organization_requests"
