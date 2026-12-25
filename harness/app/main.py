import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


from app.config import settings

from app.routers import meine_maschinen, anleitungen, produktfinder, chat, wartung, benutzer

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="Waschmaschinen-Harness")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(produktfinder.router)
app.include_router(chat.router)
app.include_router(wartung.router)
app.include_router(anleitungen.router)
# Registrierung und Anmeldung
app.include_router(benutzer.router)
# Maschinen zum Konto hinzufügen (auch aus EPREL) und auflisten
app.include_router(meine_maschinen.router)

@app.get("/health")
def health():
    return {"status": "ok"}