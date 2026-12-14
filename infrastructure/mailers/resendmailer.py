
import os
import base64
import resend

from email.message import EmailMessage
from application.ports.email_sender import EmailSender


class ResendMailer(EmailSender):

    def __init__(self):
        api_key = os.getenv("RESEND_API_KEY")

        if not api_key:
            raise ValueError("RESEND_API_KEY is not configured")

        resend.api_key = api_key

    def send(
        self,
        message: EmailMessage,
        recipients: list[str]
    ) -> None:

        try:
            params: resend.Emails.SendParams = {
                "from": "Clínica <notificaciones@ccwebdev.cc>",
                "to": recipients,
                "subject": message["Subject"],
            }

            # Reply-To
            if message.get("Reply-To"):
                params["reply_to"] = message["Reply-To"]

            # Extraer contenido MIME
            for part in message.walk():

                if part.is_multipart():
                    continue

                content_type = part.get_content_type()

                if content_type == "text/plain":
                    params["text"] = part.get_content()

                elif content_type == "text/html":
                    params["html"] = part.get_content()

            # Extraer archivos adjuntos
            attachments = []

            for part in message.walk():

                if part.is_multipart():
                    continue

                filename = part.get_filename()

                if filename:
                    content = part.get_payload(decode=True)

                    attachments.append({
                        "filename": filename,
                        "content": base64.b64encode(content).decode("utf-8"),
                        "content_type": part.get_content_type(),
                    })

            if attachments:
                params["attachments"] = attachments

            # Enviar mediante Resend
            response = resend.Emails.send(params)

            print("Email enviado correctamente")
            print("Resend response:", response)

        except Exception as exc:

            print("ERROR TYPE:", type(exc).__name__)
            print("ERROR:", str(exc))

            if hasattr(exc, "errors"):
                print("VALIDATION DETAILS:", exc.errors())

            raise
