
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization_invitation import OrganizationInvitation


class OrganizationInvitationRepository:

    @staticmethod
    #Ajoute une invitation.
    def create(
        db: Session,
        invitation: OrganizationInvitation
    ) -> OrganizationInvitation:
        """Ajoute une invitation à la session."""
        db.add(invitation)
        db.flush()
        db.refresh(invitation)
        return invitation

    @staticmethod
    #Cherche une invitation par ID
    def get_by_id(
        db: Session,
        invitation_id: int
    ) -> OrganizationInvitation | None:
        """Recherche une invitation par son ID."""
        return db.scalar(
            select(OrganizationInvitation).where(
                OrganizationInvitation.id == invitation_id
            )
        )

    @staticmethod
    #Cherche une invitation par le hash de son token
    def get_by_token_hash(
        db: Session,
        token_hash: str,
        for_update: bool = False
    ) -> OrganizationInvitation | None:
        """Recherche une invitation par le hash de son token."""
        statement = select(OrganizationInvitation).where(
            OrganizationInvitation.token_hash == token_hash
        )

        if for_update:
            statement = statement.with_for_update()

        return db.scalar(statement)

    @staticmethod
    #Récupère les invitations d'une organisation
    def get_by_organization(
        db: Session,
        organization_id: int
    ) -> list[OrganizationInvitation]:
        """Récupère les invitations d'une organisation."""
        return list(
            db.scalars(
                select(OrganizationInvitation)
                .where(
                    OrganizationInvitation.organization_id == organization_id
                )
                .order_by(OrganizationInvitation.created_at.desc())
            ).all()
        )

    @staticmethod
    #Récupère les invitations d'un utilisateur - Vérifie s'il existe déjà une invitation en attente.
    def get_pending_by_email_and_organization(
        db: Session,
        email: str,
        organization_id: int
    ) -> OrganizationInvitation | None:
        """Recherche une invitation en attente pour un email et une organisation."""
        return db.scalar(
            select(OrganizationInvitation).where(
                OrganizationInvitation.email == email,
                OrganizationInvitation.organization_id == organization_id,
                OrganizationInvitation.status == "pending"
            )
        )

    @staticmethod
    #Modifie le status ou les informations d'une invitation
    def update(
        db: Session,
        invitation: OrganizationInvitation,
        **values
    ) -> OrganizationInvitation:
        """Modifie les informations d'une invitation."""
        for key, value in values.items():
            setattr(invitation, key, value)

        db.flush()
        db.refresh(invitation)
        return invitation

"""Pourquoi for_update=True ?

Lorsqu'un utilisateur accepte une invitation, 
on pourra verrouiller temporairement la ligne 
avec SELECT FOR UPDATE. Cela évite que deux 
requêtes acceptent simultanément le même token."""