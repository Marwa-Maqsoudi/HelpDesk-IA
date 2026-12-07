"""Shared multipart layout and validated links for transactional mail."""
from html import escape
from urllib.parse import urlsplit


def language(value):
    return "en" if (value or "").lower().split("-")[0] == "en" else "fr"


class MailBody(str):
    def __new__(cls, text, locale="fr", *, link=None):
        message = super().__new__(cls, text)
        message.locale = language(locale)
        message.link = link
        return message


def secure_origin(value):
    if any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value) or "\\" in value:
        raise ValueError("Invalid frontend origin")
    base = value.rstrip("/")
    url = urlsplit(base)
    port = url.port
    if (not url.hostname or port == 0 or "@" in url.netloc or "?" in base or "#" in base or url.path
        or (url.scheme != "https" and not (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}))):
        raise ValueError("Invalid frontend origin")
    return base


def html_email(subject, body):
    locale = getattr(body, "locale", "fr")
    label = "Open secure link" if locale == "en" else "Ouvrir le lien sécurisé"
    content = []
    for block in body.split("\n\n"):
        value = block.strip()
        text = escape(value).replace("\n", "<br>")
        if value and value == getattr(body, "link", None):
            url = urlsplit(value)
            if url.hostname and not url.username and not url.password:
                try:
                    secure_origin(f"{url.scheme}://{url.netloc}")
                except ValueError:
                    pass
                else:
                    text = (
                        f'<a style="display:inline-block;background:#2563EB;color:#fff;padding:12px 18px;'
                        f'border-radius:6px;text-decoration:none" rel="noreferrer noopener" href="{escape(value, quote=True)}">{label}</a>'
                    )
        content.append(f'<p style="margin:0 0 18px;line-height:1.6;overflow-wrap:anywhere">{text}</p>')
    footer = "HelpDesk IA support" if locale == "en" else "Assistance HelpDesk IA"
    return (
        f'<!doctype html><html lang="{locale}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        '<body style="margin:0;background:#f1f5fa;color:#18334d;font-family:Arial,sans-serif">'
        '<div style="padding:18px"><div style="max-width:580px;margin:auto;background:white;border-radius:10px;'
        'border-top:5px solid #FF1744;padding:clamp(16px,5vw,30px)">'
        '<img src="cid:helpdesk-brand" alt="HelpDesk IA" width="165" height="38" '
        'style="display:block;max-width:100%;height:auto;color:#2563EB;font-weight:bold">'
        f'<h1 style="font-size:23px;line-height:1.25">{escape(subject)}</h1>{"".join(content)}'
        f'<p style="border-top:1px solid #dae3ed;padding-top:15px;color:#496178;font-size:13px">{footer}</p>'
        '</div></div></body></html>'
    )
