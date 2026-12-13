"""Outbound email port used by application use cases."""

from abc import ABC, abstractmethod
from email.message import EmailMessage


class EmailSender(ABC):
    """Contract for any provider capable of delivering email."""

    @abstractmethod
    def send(self, message: EmailMessage, recipients: list[str]) -> None:
        """Deliver a prepared message to its envelope recipients."""


class EmailSenderConfigurationError(RuntimeError):
    """Raised when the mail provider is missing required configuration."""


class EmailDeliveryError(RuntimeError):
    """Raised when the provider rejects or cannot deliver a message."""
