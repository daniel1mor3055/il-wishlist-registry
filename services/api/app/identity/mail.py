"""Outbound mail: SMTP to Mailpit locally, Brevo or Resend's HTTP API in production (D68)."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
from typing import Any

import httpx

from app.config import get_settings
from app.telemetry import record_mail

log = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"
BREVO_URL = "https://api.brevo.com/v3/smtp/email"
SUBJECT = "הקישור לרשימת הלידה שלכם"
INVITE_SUBJECT = "הזמנה לערוך את רשימת הלידה"

_WRAPPER = (
    '<div dir="rtl" lang="he" style="font-family:Arial,Helvetica,sans-serif;'
    'font-size:16px;line-height:1.6;color:#2b2b2b">'
)
_BUTTON = (
    "padding:12px 20px;border-radius:999px;background:#2b2b2b;color:#fff;"
    "text-decoration:none;display:inline-block"
)


def _html(*, before: list[str], link: str, label: str, after: list[str]) -> str:
    href = escape(link)
    parts = [_WRAPPER]
    parts += [f"<p>{escape(line)}</p>" for line in before]
    parts.append(f'<p><a href="{href}" style="{_BUTTON}">{escape(label)}</a></p>')
    parts.append(f'<p><a href="{href}">{href}</a></p>')
    parts += [f"<p>{escape(line)}</p>" for line in after]
    parts.append("</div>")
    return "".join(parts)


def _post(url: str, *, headers: dict[str, str], body: dict[str, Any]) -> bool:
    try:
        response = httpx.post(url, headers=headers, json=body, timeout=5.0)
    except httpx.HTTPError as exc:
        log.warning("mail send failed: %s", type(exc).__name__)
        return False
    if not 200 <= response.status_code < 300:
        log.warning("mail send refused: status %s", response.status_code)
        return False
    return True


def _deliver(*, to: str, subject: str, text: str, html: str) -> bool:
    settings = get_settings()
    sender = formataddr((settings.mail_from_name, settings.mail_from))

    if settings.mail_transport == "resend":
        return _post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            body={"from": sender, "to": [to], "subject": subject, "text": text, "html": html},
        )

    if settings.mail_transport == "brevo":
        return _post(
            BREVO_URL,
            headers={"api-key": settings.brevo_api_key, "accept": "application/json"},
            body={
                "sender": {"email": settings.mail_from, "name": settings.mail_from_name},
                "to": [{"email": to}],
                "subject": subject,
                "textContent": text,
                "htmlContent": html,
            },
        )

    message = EmailMessage()
    message["From"] = sender
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    message.add_alternative(html, subtype="html")
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as smtp:
            smtp.send_message(message)
        return True
    except OSError as exc:
        # Not `exc` itself: SMTPRecipientsRefused stringifies to the recipient address.
        log.warning("mail send failed: %s", type(exc).__name__)
        return False


def send_magic_link(*, to: str, link: str) -> bool:
    """Mail the one-time link. Returns whether it left the building."""
    text = (
        "היי,\n\n"
        "הקישור לעריכת רשימת הלידה שלכם:\n"
        f"{link}\n\n"
        "הקישור תקף ל-20 דקות ולשימוש אחד.\n"
        "אם לא ביקשתם אותו, אפשר להתעלם מהמייל הזה.\n"
    )
    html = _html(
        before=["היי,", "הקישור לעריכת רשימת הלידה שלכם:"],
        link=link,
        label="כניסה לרשימה",
        after=[
            "הקישור תקף ל-20 דקות ולשימוש אחד.",
            "אם לא ביקשתם אותו, אפשר להתעלם מהמייל הזה.",
        ],
    )
    accepted = _deliver(to=to, subject=SUBJECT, text=text, html=html)
    record_mail("login", accepted)
    return accepted


def send_partner_invite(*, to: str, link: str, names: str) -> bool:
    """Mail a partner invite. Failures are logged and swallowed, as with login."""
    who = " ".join(names.split()) or "מישהו"
    text = (
        "היי,\n\n"
        f"{who} מזמינים אתכם לערוך איתם את רשימת הלידה:\n"
        f"{link}\n\n"
        "הקישור תקף ל-7 ימים.\n"
        "אם לא ציפיתם להזמנה, אפשר להתעלם מהמייל הזה.\n"
    )
    html = _html(
        before=["היי,", f"{who} מזמינים אתכם לערוך איתם את רשימת הלידה:"],
        link=link,
        label="להצטרף לרשימה",
        after=[
            "הקישור תקף ל-7 ימים.",
            "אם לא ציפיתם להזמנה, אפשר להתעלם מהמייל הזה.",
        ],
    )
    accepted = _deliver(to=to, subject=INVITE_SUBJECT, text=text, html=html)
    record_mail("invite", accepted)
    return accepted
