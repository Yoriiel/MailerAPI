from fastapi import FastAPI
from dotenv import load_dotenv

load_dotenv()

from presentation.controllers.email_controller import router as email_router

app = FastAPI(
    title="Clinic Messaging API",
    version="2.0.0"
)

app.include_router(email_router)
