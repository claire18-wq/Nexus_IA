import hmac
import os
import re
import time
from collections import deque
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse

from verdict import INDISPONIBLE, analyser, creer_client

client = creer_client()
app = FastAPI()

ALERTE = Path(__file__).parent / "alerte.mp4"
LONGUEUR_MAX = 5000
DEMANDES_PAR_MINUTE = 30
WOLOF = r"\b(xaalis|yónnee|jërëjëf|nanga def|dama|sama)\b"
# Phrase d'alerte en wolof à compléter. Tant qu'elle est vide, l'alerte reste en français.
PHRASE_WOLOF = ""

demandes = deque()
verrou = Lock()


def verifier_acces(cle):
    attendue = os.getenv("API_KEY")
    if attendue and not hmac.compare_digest((cle or "").encode(), attendue.encode()):
        raise HTTPException(401, "Clé d'accès absente ou incorrecte (en-tête X-API-Key).")
    with verrou:
        maintenant = time.monotonic()
        while demandes and maintenant - demandes[0] > 60:
            demandes.popleft()
        if len(demandes) >= DEMANDES_PAR_MINUTE:
            raise HTTPException(429, "Trop de demandes, réessayez dans une minute.")
        demandes.append(maintenant)


@app.post("/sms")
def recevoir(data: dict, x_api_key: str | None = Header(default=None)):
    verifier_acces(x_api_key)
    sms = data.get("text") or ""
    if not isinstance(sms, str):
        raise HTTPException(422, "Le champ text doit être du texte.")
    if len(sms) > LONGUEUR_MAX:
        raise HTTPException(413, "Message trop long.")
    if not sms.strip():
        return {"voix": "non", "alerte": "", "verdict": INDISPONIBLE, "source": "aucune"}

    resultat = analyser(client, sms)
    danger = resultat.verdict in ("FRAUDE", "SUSPECT")
    alerte = "" if resultat.verdict == "NORMAL" else f"VERDICT : {resultat.verdict}\n{resultat.message}"
    if danger and PHRASE_WOLOF and re.search(WOLOF, sms.lower()):
        alerte = PHRASE_WOLOF
    return {"voix": "oui" if danger else "non", "alerte": alerte,
            "verdict": resultat.verdict, "source": resultat.source}


@app.get("/voix")
def voix():
    if not ALERTE.exists():
        raise HTTPException(404, "Le fichier alerte.mp4 est absent du dossier du projet.")
    return FileResponse(ALERTE)
