
from app.services.email_service import EmailService


def main() -> None:
    EmailService.send_invitation_email(
        to_email="invite@example.com",
        token="token-test-123456",
        organization_name="Entreprise Demo",
    )

    print("Email d'invitation transmis à Mailpit !")


if __name__ == "__main__":
    main()