"""FastAPI entry point and JSON adapter for the clinic messaging API."""

import asyncio
import base64
import binascii
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from application.ports.email_sender import (
    EmailDeliveryError,
    EmailSenderConfigurationError,
)
from application.usecases.send_email import (
    EmailAttachment,
    InvalidEmailRequest,
    SendEmail,
    SendEmailCommand,
)
from infrastructure.mailers.zohomailer import ZohoMailer


load_dotenv()
app = FastAPI(title="Clinic Messaging API", version="2.0.0")
send_email = SendEmail(ZohoMailer())
MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024
MAX_BATCH_ATTACHMENT_BYTES = 20 * 1024 * 1024
MAX_EMAILS_PER_REQUEST = 100
MAX_CONCURRENT_SENDS = 3
email_workers = ThreadPoolExecutor(
    max_workers=MAX_CONCURRENT_SENDS,
    thread_name_prefix="email-sender",
)
logger = logging.getLogger(__name__)


class AttachmentRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(default="application/octet-stream", max_length=255)
    content_base64: str


class EmailRequest(BaseModel):
    to: str | list[str]
    subject: str = Field(max_length=998)
    body: str
    body_type: str = "text"
    cc: str | list[str] | None = None
    bcc: str | list[str] | None = None
    reply_to: str | list[str] | None = None
    tags: list[str] = Field(default_factory=list)
    attachments: list[AttachmentRequest] = Field(default_factory=list)


class BatchRequest(BaseModel):
    emails: list[EmailRequest] = Field(min_length=1, max_length=MAX_EMAILS_PER_REQUEST)


def require_api_key(provided: str | None) -> None:
    expected = os.getenv("API_KEY")
    if not expected:
        raise HTTPException(503, "API_KEY is not configured")
    if provided != expected:
        raise HTTPException(401, "Invalid API key")


def _as_address_string(value: str | list[str] | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, list):
        return ", ".join(value)
    return value


def _to_command(item: EmailRequest) -> tuple[SendEmailCommand, int]:
    attachments: list[EmailAttachment] = []
    total_bytes = 0
    for attachment in item.attachments:
        try:
            content = base64.b64decode(attachment.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(400, f"Attachment '{attachment.filename}' is not valid Base64") from exc
        total_bytes += len(content)
        if total_bytes > MAX_ATTACHMENT_BYTES:
            raise HTTPException(413, "Attachments for each email cannot exceed 20 MB")
        attachments.append(
            EmailAttachment(
                filename=attachment.filename,
                content_type=attachment.content_type,
                content=content,
            )
        )

    to = ", ".join(item.to) if isinstance(item.to, list) else item.to
    return SendEmailCommand(
        to=to,
        subject=item.subject,
        body=item.body,
        body_type=item.body_type,
        cc=_as_address_string(item.cc),
        bcc=_as_address_string(item.bcc),
        reply_to=_as_address_string(item.reply_to),
        tags=item.tags,
        attachments=attachments,
    ), total_bytes


def _send_one(index: int, command: SendEmailCommand) -> dict[str, object]:
    try:
        message_id = send_email.execute(command)
        return {"index": index, "status": "sent", "message_id": message_id}
    except InvalidEmailRequest as exc:
        return {"index": index, "status": "failed", "error": str(exc)}
    except EmailSenderConfigurationError:
        return {
            "index": index,
            "status": "failed",
            "error": "Email provider configuration is incomplete",
        }
    except EmailDeliveryError:
        return {"index": index, "status": "failed", "error": "Email provider could not send the message"}
    except Exception as exc:
        logger.error(
            "Unexpected error while sending batch item %s (%s)",
            index,
            type(exc).__name__,
        )
        return {"index": index, "status": "failed", "error": "Unexpected email sending error"}

@app.post("/messages", status_code=200)
async def send_messages(
    request: BatchRequest,
    x_api_key: Annotated[str | None, Header()] = None,
) -> dict[str, object]:
    """Send a batch of independent emails, processing at most three concurrently."""
    require_api_key(x_api_key)

    # Decode and check all attachments before sending anything, so malformed input
    # cannot cause a partly delivered batch.
    commands: list[SendEmailCommand] = []
    batch_attachment_bytes = 0
    for item in request.emails:
        command, attachment_bytes = _to_command(item)
        batch_attachment_bytes += attachment_bytes
        if batch_attachment_bytes > MAX_BATCH_ATTACHMENT_BYTES:
            raise HTTPException(413, "Attachments in one request cannot exceed 20 MB total")
        commands.append(command)
    loop = asyncio.get_running_loop()
    futures = [
        loop.run_in_executor(email_workers, _send_one, index, command)
        for index, command in enumerate(commands, start=1)
    ]
    results = await asyncio.gather(*futures)
    sent = sum(result["status"] == "sent" for result in results)
    failed = len(results) - sent
    status = "sent" if failed == 0 else "failed" if sent == 0 else "partial_failure"
    return {
        "status": status,
        "total": len(results),
        "sent": sent,
        "failed": failed,
        "results": results,
    }
