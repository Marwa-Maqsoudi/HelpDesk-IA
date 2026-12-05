from sqlalchemy.orm import Session

from app.models.organization import Organization
from app.services.audit_service import record_audit

from app.repositories import organization_repository
from app.services.notification_service import notify_platform


class OrganizationService:
    def __init__(self, db: Session):
        self.db = db

# Récupérer une organisation à partir de son identifiant
    def get_organization(self, organization_id: int):
        organization = organization_repository.get_by_id(
            self.db, organization_id
        )
        if organization is None:
            raise ValueError("Organisation introuvable.")
        return organization

# Récupérer les organisations actives avec pagination
    def list_active_organizations(self, skip: int = 0, limit: int = 100):
        if skip < 0 or limit < 1 or limit > 100: # Vérifier que les paramètres de pagination sont valides
            raise ValueError("Paramètres de pagination invalides.")
        return organization_repository.list_active(self.db, skip, limit)

# Modifier une organisation existante
    def update_organization(self, organization_id: int, values: dict, actor_id=None):

        # Champs que l'on autorise à modifier.
        allowed_fields = {
            "name",
            "email",
            "organization_type",
            "description",
            "public_description",
        }

        # Refuser les champs non autorisés.
        if not set(values).issubset(allowed_fields):
            raise ValueError("Champ de modification non autorisé.")

        # Refuser une modification vide.
        if not values:
            raise ValueError("Aucune modification fournie.")

        # Refuser None pour les champs obligatoires.
        required_fields = {
            "name",
            "email",
            "organization_type",
            "description",
        }

        for field in required_fields:
            if field in values and values[field] is None:
                raise ValueError(f"Le champ {field} ne peut pas être vide.")

        # Vérifier que l'organisation existe.
        organization = self.get_organization(organization_id)


        try:
            # Appliquer les modifications.
            organization_repository.update(
                self.db, organization, values
            )

            record_audit(self.db, "organization_updated", organization_id, actor_id=actor_id,
                         organization_id=organization_id)
            # Valider la transaction.
            self.db.commit()

            # Actualiser l'objet.
            self.db.refresh(organization)

            return organization

        except Exception:
            # Annuler en cas d'erreur.
            self.db.rollback()
            raise
    # Récupérer toutes les organisations
    def get_all_organizations(self):
        return organization_repository.get_all(self.db)


    # Désactiver une organisation
    def deactivate_organization(self, organization_id: int, actor_id=None):
        # Vérifier que l'organisation existe
        organization = self.db.get(Organization, organization_id, with_for_update=True, populate_existing=True)
        if organization is None:
            raise ValueError("Organisation introuvable.")

        # Vérifier qu'elle est déjà active
        if not organization.is_active:
            raise ValueError("Cette organisation est déjà désactivée.")

        try:
            organization_repository.update(
                self.db,
                organization,
                {"is_active": False},
            )

            audit = record_audit(self.db, "organization_deactivated", organization_id, actor_id=actor_id,
                                 organization_id=organization_id)
            self.db.flush()
            notify_platform(self.db, f"audit:{audit.id}", "organization_deactivated",
                            data={"organization_id": organization_id})
            self.db.commit()
            self.db.refresh(organization)

            return organization

        except Exception:
            self.db.rollback()
            raise
