
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import select, text

from app.database import SessionLocal
from app.models.organization import Organization
from app.models.organization_invitation import OrganizationInvitation
from app.models.organization_member import OrganizationMember
from app.models.user import User

from app.repositories.organization_member_repository import (
    OrganizationMemberRepository
)
from app.services.organization_invitation_service import (
    OrganizationInvitationService
)


def _assert_isolated_postgres_database(db):
    assert db.get_bind().dialect.name == "postgresql", (
        "Ces tests de concurrence exigent PostgreSQL."
    )
    assert db.scalar(text("SELECT current_database()")) == "helpdesk_ia_test", (
        "Refus d'écrire hors de la base PostgreSQL isolée helpdesk_ia_test."
    )


@pytest.fixture
def invitation_concurrency_data():
    # Données propres à ces tests, avec identifiants uniques
    import uuid

    suffix = uuid.uuid4().hex[:12]

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        organization = Organization(
            name=f"Concurrency {suffix}",
            email=f"org-{suffix}@test.com",
            slug=f"concurrency-{suffix}",
            organization_type="Enterprise",
            description="Test de concurrence"
        )

        owner = User(
            full_name="Owner",
            email=f"owner-{suffix}@test.com",
            password_hash="hashed_password"
        )

        db.add_all([organization, owner])
        db.flush()

        OrganizationMemberRepository.create(
            db, owner.id, organization.id, "owner"
        )

        db.commit()
        organization_id = organization.id
        owner_id = owner.id

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        invitation, token = OrganizationInvitationService.create_invitation(
            db,
            owner_id,
            organization_id,
            f"invite-{suffix}@test.com"
        )
        invitation_id = invitation.id

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        invited_user = User(
            full_name="Invited User",
            email=f"invite-{suffix}@test.com",
            password_hash="hashed_password"
        )
        db.add(invited_user)
        db.commit()
        invited_user_id = invited_user.id

    yield {
        "organization_id": organization_id,
        "owner_id": owner_id,
        "invited_user_id": invited_user_id,
        "invitation_id": invitation_id,
        "token": token
    }

    # Nettoyage après le test
    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        db.query(Organization).filter(
            Organization.id == organization_id
        ).delete()
        db.query(User).filter(
            User.id.in_([owner_id, invited_user_id])
        ).delete(synchronize_session=False)
        db.commit()


def test_two_simultaneous_acceptances(invitation_concurrency_data):
    data = invitation_concurrency_data
    barrier = Barrier(2)

    def accept():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            barrier.wait(timeout=10)
            try:
                OrganizationInvitationService.accept_invitation(
                    db,
                    data["invited_user_id"],
                    data["token"]
                )
                return "success"
            except ValueError:
                return "rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(accept) for _ in range(2)]
        results = [future.result(timeout=20) for future in futures]

    assert sorted(results) == ["rejected", "success"]

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        invitation = db.get(
            OrganizationInvitation, data["invitation_id"]
        )

        memberships = db.scalars(
            select(OrganizationMember).where(
                OrganizationMember.user_id == data["invited_user_id"],
                OrganizationMember.organization_id == data["organization_id"]
            )
        ).all()

        assert invitation.status == "accepted"
        assert len(memberships) == 1
        assert memberships[0].is_active is True


def test_accept_and_revoke_simultaneously(invitation_concurrency_data):
    data = invitation_concurrency_data
    barrier = Barrier(2)

    def accept():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            barrier.wait(timeout=10)
            try:
                OrganizationInvitationService.accept_invitation(
                    db,
                    data["invited_user_id"],
                    data["token"]
                )
                return "accepted"
            except ValueError:
                return "rejected"

    def revoke():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            barrier.wait(timeout=10)
            try:
                OrganizationInvitationService.revoke_invitation(
                    db,
                    data["owner_id"],
                    data["organization_id"],
                    data["invitation_id"]
                )
                return "revoked"
            except ValueError:
                return "rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        future_accept = executor.submit(accept)
        future_revoke = executor.submit(revoke)

        results = [
            future_accept.result(timeout=20),
            future_revoke.result(timeout=20)
        ]

    assert results.count("rejected") == 1
    assert (
        "accepted" in results or "revoked" in results
    )

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        invitation = db.get(
            OrganizationInvitation, data["invitation_id"]
        )

        membership = db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.user_id == data["invited_user_id"],
                OrganizationMember.organization_id == data["organization_id"]
            )
        )

        if invitation.status == "accepted":
            assert membership is not None
            assert membership.is_active is True

        elif invitation.status == "revoked":
            assert membership is None

        else:
            pytest.fail(
                f"Statut final inattendu : {invitation.status}"
            )

""" ThreadPoolExecutor : Lance deux opérations dans des threads différents.
    Barrier(2) : Synchronise le départ des deux opérations.
    SessionLocal() : Crée une session SQLAlchemy indépendante pour chaque opération.
    future.result(timeout=20) : Évite qu'un test reste bloqué indéfiniment.
    uuid.uuid4() : Génère des identifiants uniques pour éviter les collisions entre tests."""
