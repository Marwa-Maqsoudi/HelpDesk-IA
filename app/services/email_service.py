
import os
import smtplib    #Bibliothèque Python permettant d'envoyer des emails via SMTP

#EmailMessage: Construit un email avec expéditeur, destinataire, sujet et contenu
from email.message import EmailMessage
from dotenv import load_dotenv

from app.services.email_templates import html_email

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
        message.add_alternative(html_email(subject, body), subtype="html")

        # 3. Se connecter au serveur SMTP
        with smtplib.SMTP(
            smtp_host,
            smtp_port,
            timeout=10,  #Évite une attente illimitée si Mailpit ne répond pas
        ) as smtp:

            # 4. Envoyer l'email
            #smtp.send_message():Transmet l'email au serveur SMTP
            smtp.send_message(message)
