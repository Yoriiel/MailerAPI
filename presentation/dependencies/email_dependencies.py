import os
from concurrent.futures import ThreadPoolExecutor

from application.usecases.send_email import SendEmail
from infrastructure.mailers.zohomailer import ZohoMailer

send_email = SendEmail(ZohoMailer())

email_workers = ThreadPoolExecutor(
    max_workers=int(os.getenv("MAX_CONCURRENT_SENDS", "5")),
    thread_name_prefix="email-sender",
)