"""FastAPI entry point and HTTP adapter for the messaging API."""

import os
from typing import Annotated

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile

from application.ports.email_sender import (
    EmailDeliveryError,
    EmailSenderConfigurationError,
)
from application.usecases.send_email import (
    AttachmentTooLarge,
    EmailAttachment,
    InvalidEmailRequest,
    SendEmail,
    SendEmailCommand,
)
from infrastructure.mailers.zohomailer import ZohoMailer

load_dotenv()
app = FastAPI(title="Clinic Messaging API", version="1.0.0")
send_email = SendEmail(
    ZohoMailer() 
)

def require_api_key(provided: str | None) -> None:
    expected = os.getenv("API_KEY")
    if not expected:
        raise HTTPException(503, "API_KEY is not configured")
    if provided != expected:
        raise HTTPException(401, "Invalid API key")

@app.post("/messages", status_code=202)
async def send_message(
    to: Annotated[str, Form(description="Comma-separated recipient email addresses")],
    subject: Annotated[str, Form()],
    body: Annotated[str, Form()],
    body_type: Annotated[str, Form()] = "text",
    cc: Annotated[str | None, Form(description="Optional comma-separated copy recipients")] = None,
    bcc: Annotated[str | None, Form(description="Optional hidden copy recipients")] = None,
    reply_to: Annotated[str | None, Form()] = None,
    tags: Annotated[list[str] | None, Form(description="Optional labels for email headers")] = None,
    attachments: Annotated[list[UploadFile] | None, File()] = None,
    x_api_key: Annotated[str | None, Header()] = None,
):
    """Send a message. `cc` is a copy recipient, not a forwarded email."""
    require_api_key(x_api_key)

    email_attachments = []
    total_bytes = 0
    for upload in attachments or []:
        content = await upload.read(20 * 1024 * 1024 + 1)
        total_bytes += len(content)
        if total_bytes > 20 * 1024 * 1024:
            raise HTTPException(413, "Attachments exceed the 20 MB total limit")
        email_attachments.append(
            EmailAttachment(
                filename=upload.filename or "attachment",
                content_type=upload.content_type or "application/octet-stream",
                content=content,
            )
        )

    command = SendEmailCommand(
        to=to,
        subject=subject,
        body=body,
        body_type=body_type,
        cc=cc,
        bcc=bcc,
        reply_to=reply_to,
        tags=tags or [],
        attachments=email_attachments,
    )
    try:
        message_id = send_email.execute(command)
    except AttachmentTooLarge as exc:
        raise HTTPException(413, str(exc)) from exc
    except InvalidEmailRequest as exc:
        raise HTTPException(400, str(exc)) from exc
    except (EmailSenderNotConfigured, EmailSenderConfigurationError) as exc:
        raise HTTPException(503, str(exc)) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(502, "Email provider could not send the message") from exc

    return {"status": "accepted", "message_id": message_id}
