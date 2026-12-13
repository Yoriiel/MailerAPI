"""Zoho Mail SMTP adapter implementing the application email port."""

import os
import smtplib
from email.message import EmailMessage

from application.ports.email_sender import (
    EmailDeliveryError,
    EmailSender,
    EmailSenderConfigurationError,
)


class ZohoMailer(EmailSender):
    """Send messages through Zoho Mail's SMTP service.

    Set SMTP_HOST to the Zoho data-center host for the mailbox. The default,
    smtppro.zoho.com, is for paid, domain-based Zoho Mail accounts.
    """

    def send(self, message: EmailMessage, recipients: list[str]) -> None:
        host = os.getenv("SMTP_HOST", "smtppro.zoho.com")
        user = os.getenv("SMTP_USER")
        password = os.getenv("SMTP_PASSWORD")
        if not user or not password:
            raise EmailSenderConfigurationError(
                "SMTP_USER and SMTP_PASSWORD must be configured for Zoho Mail"
            )

        from_address = os.getenv("SMTP_FROM", user)
        if not from_address:
            raise EmailSenderConfigurationError(
                "SMTP_FROM (or SMTP_USER) must be configured for Zoho Mail"
            )
        message["From"] = from_address

        try:
            port = int(os.getenv("SMTP_PORT", "587"))
            with smtplib.SMTP(host, port, timeout=20) as smtp:
                smtp.starttls()
                smtp.login(user, password)
                smtp.send_message(message, to_addrs=recipients)
        except (smtplib.SMTPException, OSError, ValueError) as exc:
            raise EmailDeliveryError("Zoho Mail could not send the message") from exc
