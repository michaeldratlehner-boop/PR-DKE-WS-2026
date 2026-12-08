import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


from app.config import settings
from app.routers import produktfinder, chat, wartung, upload

from app.routers import produktfinder, chat, wartung, benutzer, eprel

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="Waschmaschinen-Harness")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(produktfinder.router)
app.include_router(chat.router)
app.include_router(wartung.router)
app.include_router(upload.router)
# Registrierung und Anmeldung
app.include_router(benutzer.router)
# Waschmaschinen aus der EU-Datenbank EPREL suchen und speichern
app.include_router(eprel.router)

@app.get("/health")
def health():
    return {"status": "ok"}