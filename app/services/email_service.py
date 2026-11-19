
import os
import smtplib    #Bibliothèque Python permettant d'envoyer des emails via SMTP

#EmailMessage: Construit un email avec expéditeur, destinataire, sujet et contenu
from email.message import EmailMessage   
from dotenv import load_dotenv

from urllib.parse import urlencode

#load_dotenv():Charge les variables du fichier .env
load_dotenv()


class EmailService:

    @staticmethod
    def send_email(
        to_email: str,
        subject: str,
        body: str,
    ) -> None:

        # 1. Lire la configuration SMTP
        smtp_host = os.getenv("SMTP_HOST", "localhost")
        smtp_port = int(os.getenv("SMTP_PORT", "1025"))
        from_email = os.getenv(
            "SMTP_FROM_EMAIL",
            "no-reply@helpdesk.local",
        )

        # 2. Construire le message
        message = EmailMessage()
        message["From"] = from_email
        message["To"] = to_email
        message["Subject"] = subject

        message.set_content(body)

        # 3. Se connecter au serveur SMTP
        with smtplib.SMTP(
            smtp_host,
            smtp_port,
            timeout=10,  #Évite une attente illimitée si Mailpit ne répond pas
        ) as smtp:

            # 4. Envoyer l'email
            #smtp.send_message():Transmet l'email au serveur SMTP
            smtp.send_message(message)

    
    @staticmethod
    def send_invitation_email(
        to_email: str,  #adresse de la personne invitée
        token: str,   #jeton secret généré par OrganizationInvitationService
        organization_name: str,   #nom de l'organisation
    ) -> None:

        frontend_url = os.getenv(
            "FRONTEND_URL",
            "http://localhost:5173",
        ).rstrip("/")

        # Construire le lien d'invitation
        query = urlencode({"token": token})     #urlencode() : encode correctement le token dans le lien
        invitation_link = (
            f"{frontend_url}/accept-invitation?{query}"
        )

        subject = f"Invitation à rejoindre {organization_name}"

        body = (
            "Bonjour,\n\n"
            f"Vous avez été invité(e) à rejoindre "
            f"l'organisation {organization_name} sur HelpDesk IA.\n\n"
            "Pour accepter cette invitation, "
            "ouvrez le lien suivant :\n"
            f"{invitation_link}\n\n"
            "Cette invitation est valable pendant 7 jours.\n\n"
            "Si vous n'êtes pas à l'origine de cette demande, "
            "vous pouvez ignorer cet email.\n\n"
            "L'équipe HelpDesk IA"
        )

        #send_email() : réutilise notre méthode SMTP déjà testée
        EmailService.send_email(
            to_email=to_email,
            subject=subject,
            body=body,
        )
