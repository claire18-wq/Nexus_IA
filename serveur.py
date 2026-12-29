import base64
import binascii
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
from groq import GroqError
from pydantic import BaseModel, Field

from signaux import alerte_wolof
from transcription import HISTORIQUE_MAX, juger, transcrire
from verdict import INDISPONIBLE, analyser, creer_client

DOSSIER = Path(__file__).parent
# .env n'est jamais publié : sans lui, le serveur se croit en ligne et exige une clé, même si VERCEL manque
EN_LIGNE = bool(os.getenv("VERCEL")) or not (DOSSIER / ".env").exists()
CLE_MIN = 24

try:
    client = creer_client()
except GroqError:
    if not EN_LIGNE:
        raise
    client = None  # /sante signale alors une configuration incomplète

# En ligne, les pages de documentation sont fermées
app = FastAPI(**({"docs_url": None, "redoc_url": None, "openapi_url": None} if EN_LIGNE else {}))

ALERTE = DOSSIER / "alerte.mp4"
LONGUEUR_MAX = 5000
DEMANDES_PAR_MINUTE = 30

demandes = deque()
verrou = Lock()


def cle_attendue():
    return (os.getenv("API_KEY") or "").strip()


def configuration_complete():
    return client is not None and len(cle_attendue()) >= CLE_MIN


def verifier_cle(x_api_key: str | None = Header(default=None)):
    if EN_LIGNE and not configuration_complete():
        raise HTTPException(503, "Serveur non configuré : vérifiez GROQ_API_KEY et API_KEY "
                                 f"({CLE_MIN} caractères au moins), puis redéployez.")
    attendue = cle_attendue()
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
            sms = texte
        else:
            sms = json.loads(texte).get("text") or ""
    except (ValueError, AttributeError):
        raise HTTPException(422, 'Envoyez {"text": "..."} en JSON, ou le SMS en text/plain.') from None
    if not isinstance(sms, str):
        raise HTTPException(422, "Le champ text doit être du texte.")
    if len(sms) > LONGUEUR_MAX:
        raise HTTPException(413, "Message trop long.")
    return sms


def extrait(sms, longueur=45):
    sms = " ".join(sms.split())
    if len(sms) <= longueur:
        return sms
    debut = sms[:longueur]
    return (debut.rsplit(" ", 1)[0] if " " in debut else debut[:-1]).rstrip(" ,;:.") + "…"


def alerte_courte(sms, resultat):
    """Texte pour une notification : l'essentiel d'abord, car le téléphone coupe après environ 170 caractères."""
    if resultat.verdict not in ("FRAUDE", "SUSPECT"):
        return ""  # le téléphone ne réagit qu'à une tentative d'arnaque
    wolof = alerte_wolof(sms, resultat.verdict)
    conseil = {"FRAUDE": "N'envoyez pas d'argent, ne donnez aucun code.",
               "SUSPECT": "Vérifiez avant d'envoyer de l'argent ou un code."}[resultat.verdict]
    lignes = [f"VERDICT : {resultat.verdict}", conseil, resultat.contact, f"SMS : « {extrait(sms)} »"]
    if wolof:
        lignes = [wolof, lignes[0], *lignes[2:]]  # la phrase wolof donne déjà le conseil
    if resultat.explication:
        lignes.append("Pourquoi : " + " ".join(resultat.explication.split()))
    return "\n".join(lignes)


@app.get("/sante")
def sante():
    if EN_LIGNE:
        return {"etat": "ok", "configuration_complete": "oui" if configuration_complete() else "non"}
    return {"etat": "ok"}


@app.post("/sms", dependencies=[Depends(verifier_cle), Depends(limiter)])
def recevoir(sms: str = Depends(lire_sms), format: Literal["json", "texte"] = "json"):
    if format == "texte":
        return PlainTextResponse(alerte_courte(sms, analyser(client, sms)) if sms.strip() else "")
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


class Morceau(BaseModel):
    audio: str = Field(max_length=4_000_000)  # en base64 ; Vercel refuse au-delà de 4,5 Mo
    format: Literal["webm", "mp4", "ogg", "wav"]
    historique: str = Field(default="", max_length=HISTORIQUE_MAX)


@app.get("/ecoute")
def page_ecoute():
    # Page sans secret : la clé est demandée au téléphone, puis vérifiée par /appel
    return FileResponse(DOSSIER / "ecoute.html", headers={"Cache-Control": "no-cache"})


@app.post("/appel", dependencies=[Depends(verifier_cle), Depends(limiter)])
def appel(morceau: Morceau):
    """Un passage d'appel. Le téléphone garde l'historique : rien n'est conservé ici."""
    try:
        son = base64.b64decode(morceau.audio, validate=True)
    except binascii.Error:
        raise HTTPException(422, "Son illisible.") from None
    try:
        texte, fiable = transcrire(client, son, f"morceau.{morceau.format}")
    except Exception as erreur:
        print("Morceau non transcrit :", type(erreur).__name__)
        raise HTTPException(502, "Passage non transcrit.") from None
    historique, resultat = juger(client, texte, fiable, morceau.historique)
    return {"entendu": texte, "fiable": fiable, "historique": historique,
            "verdict": resultat.verdict if resultat else "", "message": resultat.message if resultat else ""}


@app.get("/voix", dependencies=[Depends(verifier_cle)])
def voix():
    if not ALERTE.exists():
        raise HTTPException(404, "Le fichier alerte.mp4 est absent du dossier du projet.")
    return FileResponse(ALERTE)
