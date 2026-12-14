"""Application use case for composing and sending an email message."""

from dataclasses import dataclass, field
from email.message import EmailMessage
import uuid

from pydantic import EmailStr, TypeAdapter, ValidationError

from application.ports.email_sender import EmailSender


MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024
_email_adapter = TypeAdapter(EmailStr)


class InvalidEmailRequest(ValueError):
    """The requested message is invalid."""


class AttachmentTooLarge(InvalidEmailRequest):
    """The total attachment payload exceeds the supported limit."""


@dataclass(frozen=True)
class EmailAttachment:
    filename: str
    content_type: str
    content: bytes


@dataclass(frozen=True)
class SendEmailCommand:
    to: str
    subject: str
    body: str
    body_type: str = "text"
    cc: str | None = None
    bcc: str | None = None
    reply_to: str | None = None
    tags: list[str] = field(default_factory=list)
    attachments: list[EmailAttachment] = field(default_factory=list)





class SendEmail:

    def __init__(self, email_sender: EmailSender) -> None:
        self._email_sender = email_sender


    @staticmethod
    def _parse_addresses(raw: str, field_name: str, *, optional: bool = False) -> list[str]:
        if "\r" in raw or "\n" in raw:
            raise InvalidEmailRequest(f"Invalid {field_name}")
        addresses = [part.strip() for part in raw.split(",") if part.strip()]
        if not addresses and not optional:
            raise InvalidEmailRequest(f"At least one {field_name} address is required")
        try:
            return [str(_email_adapter.validate_python(address)) for address in addresses]
        except ValidationError as exc:
            raise InvalidEmailRequest(f"Invalid email address in {field_name}") from exc

    def execute(self, command: SendEmailCommand) -> str:
        if command.body_type not in {"text", "html"}:
            raise InvalidEmailRequest("body_type must be 'text' or 'html'")
        if not command.subject.strip() or "\r" in command.subject or "\n" in command.subject:
            raise InvalidEmailRequest("Invalid subject")

        recipients = self._parse_addresses(command.to, "to")
        cc_addresses = self._parse_addresses(command.cc or "", "cc", optional=True)
        bcc_addresses = self._parse_addresses(command.bcc or "", "bcc", optional=True)
        reply_addresses = self._parse_addresses(command.reply_to or "", "reply_to", optional=True)
        envelope_recipients = recipients + cc_addresses + bcc_addresses
        if len(envelope_recipients) > 50:
            raise InvalidEmailRequest("A message can have at most 50 recipients")

        message = EmailMessage()
        message["To"] = ", ".join(recipients)
        if cc_addresses:
            message["Cc"] = ", ".join(cc_addresses)
        if reply_addresses:
            message["Reply-To"] = ", ".join(reply_addresses)
        message["Subject"] = command.subject
        message["X-Message-ID"] = str(uuid.uuid4())

        safe_tags = [tag.strip() for tag in command.tags if tag.strip()]
        if any("\r" in tag or "\n" in tag for tag in safe_tags):
            raise InvalidEmailRequest("Invalid tag")
        if safe_tags:
            message["X-Clinic-Tags"] = ", ".join(safe_tags[:20])

        if command.body_type == "html":
            message.set_content("This message contains an HTML body.")
            message.add_alternative(command.body, subtype="html")
        else:
            message.set_content(command.body)

        total_bytes = 0
        for attachment in command.attachments:
            total_bytes += len(attachment.content)
            if total_bytes > MAX_ATTACHMENT_BYTES:
                raise AttachmentTooLarge("Attachments exceed the 20 MB total limit")
            maintype, _, subtype = attachment.content_type.partition("/")
            if not subtype:
                maintype, subtype = "application", "octet-stream"
            filename = attachment.filename.replace("\r", "").replace("\n", "")
            message.add_attachment(
                attachment.content,
                maintype=maintype,
                subtype=subtype,
                filename=filename,
            )

        self._email_sender.send(message, envelope_recipients)
        return message["X-Message-ID"]
