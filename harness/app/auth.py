"""Anmeldung prüfen: liefert die Benutzer-id zum Bearer-Token."""

import logging

from fastapi import Header, HTTPException

from app.db import benutzer_aus_token

logger = logging.getLogger(__name__)


def aktueller_benutzer(authorization: str | None = Header(default=None)) -> int:
    """FastAPI-Abhängigkeit: 401, wenn kein gültiges Token mitgeschickt wurde."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Bitte melde dich an.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        return benutzer_aus_token(token)
    except Exception:
        logger.info("Token abgelehnt", exc_info=True)
        raise HTTPException(
            status_code=401,
            detail="Die Anmeldung ist abgelaufen. Bitte melde dich erneut an.",
        ) from None
