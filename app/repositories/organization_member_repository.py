
from sqlalchemy.orm import Session

from app.models.organization_member import OrganizationMember


class OrganizationMemberRepository:

    @staticmethod
    #Créer une adhésion
    def create(
        db: Session,
        user_id: int,
        organization_id: int,
        role: str = "member"
    ) -> OrganizationMember:
        membership = OrganizationMember(
            user_id=user_id,
            organization_id=organization_id,
            role=role
        )
        db.add(membership)
        db.flush()
        return membership

    @staticmethod
    #Chercher une adhésion par ID
    def get_by_id(
        db: Session,
        membership_id: int
    ) -> OrganizationMember | None:
        return db.query(OrganizationMember).filter(
            OrganizationMember.id == membership_id
        ).first()

    @staticmethod
    #Vérifier l'adhésion d'un utilisateur à une organisation
    def get_by_user_and_organization(
        db: Session,
        user_id: int,
        organization_id: int
    ) -> OrganizationMember | None:
        return db.query(OrganizationMember).filter(
            OrganizationMember.user_id == user_id,
            OrganizationMember.organization_id == organization_id
        ).first()

    @staticmethod
    #	Récupérer les membres d'une organisation
    def get_by_organization(
        db: Session,
        organization_id: int
    ) -> list[OrganizationMember]:
        return db.query(OrganizationMember).filter(
            OrganizationMember.organization_id == organization_id
        ).all()

    @staticmethod
    #Récupérer les organisations d'un utilisateur
    def get_by_user(
        db: Session,
        user_id: int
    ) -> list[OrganizationMember]:
        return db.query(OrganizationMember).filter(
            OrganizationMember.user_id == user_id
        ).all()

    @staticmethod
    #Modifier une adhésion
    def update(
        db: Session,
        membership: OrganizationMember,
        **changes
    ) -> OrganizationMember:
        for key, value in changes.items():
            setattr(membership, key, value)

        db.flush()
        return membership

    @staticmethod
    #Désactiver une adhésion sans la supprimer
    def deactivate(
        db: Session,
        membership: OrganizationMember
    ) -> OrganizationMember:
        membership.is_active = False
        db.flush()
        return membership
