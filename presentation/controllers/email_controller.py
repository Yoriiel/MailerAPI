import asyncio
import logging
import base64
import binascii
import os

from fastapi import APIRouter, Depends, HTTPException

from domain.entitites.EmailRequest import BatchRequest
from presentation.dependencies.email_dependencies import (send_email,email_workers)
from presentation.dependencies.authentication import require_api_key
from application.usecases.send_email import (EmailAttachment,InvalidEmailRequest,SendEmailCommand)
from application.ports.email_sender import (EmailDeliveryError,EmailSenderConfigurationError)

router = APIRouter(tags=["Messages"])
logger = logging.getLogger(__name__)


def as_address_string(value):
    if value is None:
        return None

    return ", ".join(value) if isinstance(value, list) else value


def to_command(item):
    attachments = []
    total_bytes = 0

    for attachment in item.attachments:
        try:
            content = base64.b64decode(
                attachment.content_base64,
                validate=True
            )
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(
                400,
                f"Attachment '{attachment.filename}' is not valid Base64"
            ) from exc

        total_bytes += len(content)

        if total_bytes > int(os.getenv("MAX_ATTACHMENT_BYTES", "20971520")):
            raise HTTPException(413, "Attachments exceed the allowed size")

        attachments.append(
            EmailAttachment(
                filename=attachment.filename,
                content_type=attachment.content_type,
                content=content,
            )
        )

    return SendEmailCommand(
        to=as_address_string(item.to),
        subject=item.subject,
        body=item.body,
        body_type=item.body_type,
        cc=as_address_string(item.cc),
        bcc=as_address_string(item.bcc),
        reply_to=as_address_string(item.reply_to),
        tags=item.tags,
        attachments=attachments,
    ), total_bytes


def send_one(index, command):
    try:
        message_id = send_email.execute(command)

        return {
            "index": index,
            "status": "sent",
            "message_id": message_id
        }

    except InvalidEmailRequest as exc:
        return {"index": index, "status": "failed", "error": str(exc)}

    except EmailSenderConfigurationError:
        return {
            "index": index,
            "status": "failed",
            "error": "Email provider configuration is incomplete"
        }
    except EmailDeliveryError as exc:
        logger.exception(
            "Email delivery failed | Item: %s | Error: %s",
            index,
            str(exc)
        )

        return {
            "index": index,
            "status": "failed",
            "error": "Email provider could not send the message"
        }

    except Exception as exc:
        logger.error(
            "Unexpected error on batch item %s (%s)",
            index,
            type(exc).__name__
        )

        return {
            "index": index,
            "status": "failed",
            "error": "Unexpected email sending error"
        }


@router.post("/messages", status_code=200, dependencies=[Depends(require_api_key)])
async def send_messages(request: BatchRequest):

    commands = []
    batch_attachment_bytes = 0

    for item in request.emails:
        command, attachment_bytes = to_command(item)

        batch_attachment_bytes += attachment_bytes

        if batch_attachment_bytes > int(
            os.getenv("MAX_BATCH_ATTACHMENT_BYTES", "20971520")
        ):
            raise HTTPException(
                413,
                "Attachments in one request exceed the allowed size"
            )

        commands.append(command)

    loop = asyncio.get_running_loop()

    futures = [
        loop.run_in_executor(email_workers, send_one, index, command)
        for index, command in enumerate(commands, start=1)
    ]

    results = await asyncio.gather(*futures)

    sent = sum(result["status"] == "sent" for result in results)
    failed = len(results) - sent

    status = (
        "sent" if failed == 0
        else "failed" if sent == 0
        else "partial_failure"
    )

    return {
        "status": status,
        "total": len(results),
        "sent": sent,
        "failed": failed,
        "results": results
    }
