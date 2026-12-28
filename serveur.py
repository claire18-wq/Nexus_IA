import hmac
import json
import os
import time
from collections import deque
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse

from signaux import alerte_wolof
from verdict import INDISPONIBLE, analyser, creer_client

client = creer_client()
app = FastAPI()

ALERTE = Path(__file__).parent / "alerte.mp4"
LONGUEUR_MAX = 5000
DEMANDES_PAR_MINUTE = 30

demandes = deque()
verrou = Lock()


def verifier_cle(x_api_key: str | None = Header(default=None)):
    attendue = os.getenv("API_KEY")
    if attendue and not hmac.compare_digest((x_api_key or "").encode(), attendue.encode()):
        raise HTTPException(401, "Clé d'accès absente ou incorrecte (en-tête X-API-Key).")


def limiter():
    with verrou:
        maintenant = time.monotonic()
        while demandes and maintenant - demandes[0] > 60:
            demandes.popleft()
        if len(demandes) >= DEMANDES_PAR_MINUTE:
            raise HTTPException(429, "Trop de demandes, réessayez dans une minute.")
        demandes.append(maintenant)


async def lire_sms(request: Request):
    """Accepte {"text": "..."} ou le SMS brut en text/plain.

    Le texte brut évite qu'un guillemet dans un SMS casse le JSON écrit par le téléphone.
    """
    corps = b""
    async for morceau in request.stream():
        corps += morceau
        if len(corps) > 8 * LONGUEUR_MAX:
            raise HTTPException(413, "Message trop long.")
    try:
        texte = corps.decode("utf-8")
        if request.headers.get("content-type", "").lower().startswith("text/plain"):
            return texte
        texte = json.loads(texte).get("text") or ""
    except (ValueError, AttributeError):
        raise HTTPException(422, 'Envoyez {"text": "..."} en JSON, ou le SMS en text/plain.') from None
    if not isinstance(texte, str):
        raise HTTPException(422, "Le champ text doit être du texte.")
    return texte


@app.get("/sante")
def sante():
    return {"etat": "ok"}


@app.post("/sms", dependencies=[Depends(verifier_cle), Depends(limiter)])
def recevoir(sms: str = Depends(lire_sms), format: Literal["json", "texte"] = "json"):
    reponse = analyser_sms(sms)
    # En texte, le téléphone n'a qu'à afficher la réponse ; elle est vide si tout est normal
    return PlainTextResponse(reponse["alerte"]) if format == "texte" else reponse


def analyser_sms(sms):
    if len(sms) > LONGUEUR_MAX:
        raise HTTPException(413, "Message trop long.")
    if not sms.strip():
        return {"voix": "non", "alerte": "", "verdict": INDISPONIBLE, "source": "aucune"}

    resultat = analyser(client, sms)
    danger = resultat.verdict in ("FRAUDE", "SUSPECT")
    alerte = "" if resultat.verdict == "NORMAL" else f"VERDICT : {resultat.verdict}\n{resultat.message}"
    wolof = alerte_wolof(sms, resultat.verdict)
    if wolof:
        alerte = f"{wolof}\n{alerte}"
    return {"voix": "oui" if danger else "non", "alerte": alerte,
            "verdict": resultat.verdict, "source": resultat.source}


@app.get("/voix", dependencies=[Depends(verifier_cle)])
def voix():
    if not ALERTE.exists():
        raise HTTPException(404, "Le fichier alerte.mp4 est absent du dossier du projet.")
    return FileResponse(ALERTE)
