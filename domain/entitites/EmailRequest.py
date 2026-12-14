from pydantic import BaseModel, Field
import os

MAX_EMAILS_PER_REQUEST = int(os.getenv("MAX_EMAILS_PER_REQUEST", "100"))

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
    emails: list[EmailRequest] = Field(
        min_length=1,
        max_length=MAX_EMAILS_PER_REQUEST,
    )
