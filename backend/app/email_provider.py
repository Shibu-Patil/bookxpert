"""
Email providers — Python port of per/hrms/backend/src/notifications/email.provider.ts.

Providers (EMAIL_PROVIDER):
  preview / console / noop  dev only, prints metadata to terminal, refused in production
  smtp                      Gmail App Password via smtplib (smtp.gmail.com:587, STARTTLS)
  webhook                   Google Apps Script Gmail (scripts/gmail-webhook.gs):
                            POST {secret,to,subject,text,template} -> requires {ok:true}
Same templates and email_logs row apply to every provider; bodies are never stored.
"""
import json
import logging
import smtplib
import ssl
import time
import urllib.error
import urllib.request
from email.message import EmailMessage
from .config import settings

log = logging.getLogger("mail")


class EmailPayload:
    def __init__(self, to, subject, text, template, metadata=None):
        self.to, self.subject, self.text, self.template = to, subject, text, template
        self.metadata = metadata or {}


class ConsoleProvider:
    name = "console"
    def send(self, p: EmailPayload):
        mid = f"console-{int(time.time()*1000)}"
        log.info(f"[mail:{p.template}] -> {p.to} | {p.subject}")
        return mid, self.name


class PreviewProvider(ConsoleProvider):
    name = "preview"
    def send(self, p: EmailPayload):
        mid, _ = super().send(p)
        log.info(f"[mail:preview] -> {p.to} | {p.subject}")
        return mid.replace("console", "preview"), self.name


class NoopProvider:
    name = "noop"
    def send(self, p): return f"noop-{int(time.time()*1000)}", self.name


class SmtpProvider:
    name = "smtp"
    def send(self, p: EmailPayload):
        msg = EmailMessage()
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = p.to
        msg["Subject"] = p.subject
        msg.set_content(p.text)
        ctx = ssl.create_default_context()
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as s:
            if settings.SMTP_SECURE:
                s.starttls(context=ctx)
            elif settings.SMTP_PORT == 587:
                s.starttls(context=ctx)
            if settings.SMTP_USER:
                s.login(settings.SMTP_USER, settings.SMTP_PASS)
            s.send_message(msg)
        return f"smtp-{int(time.time()*1000)}", self.name


class WebhookProvider:
    """Google Apps Script web app that sends via MailApp (Gmail quota of the owner)."""
    name = "webhook"
    def send(self, p: EmailPayload):
        if not settings.MAIL_WEBHOOK_URL or not settings.MAIL_WEBHOOK_SECRET:
            raise RuntimeError("MAIL_WEBHOOK_URL and MAIL_WEBHOOK_SECRET are required")
        body = json.dumps({
            "secret": settings.MAIL_WEBHOOK_SECRET,
            "to": p.to, "subject": p.subject, "text": p.text, "template": p.template,
        }).encode()
        req = urllib.request.Request(
            settings.MAIL_WEBHOOK_URL, data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                result = json.loads(resp.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Mail webhook failed ({e.code})")
        except Exception as e:
            raise RuntimeError(f"Mail webhook returned a non-JSON/unreachable response: {e}")
        if result.get("ok") is not True:
            raise RuntimeError(f"Mail webhook did not confirm delivery: {result.get('error') or result}")
        return f"webhook-{int(time.time()*1000)}", self.name


def create_provider(name: str):
    return {"noop": NoopProvider(), "preview": PreviewProvider(), "smtp": SmtpProvider(),
            "webhook": WebhookProvider()}.get(name, ConsoleProvider())


_provider = create_provider(settings.EMAIL_PROVIDER)


def get_provider():
    return _provider
