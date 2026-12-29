"""Transcrit et juge un appel, en français ou en wolof. Sert à ecoute.py (micro du PC) et à la page /ecoute."""
import os
import re

import httpx

from signaux import reperer, simplifier
from verdict import MODELES, analyser

HISTORIQUE_MAX = 6000
MOTS = r"code|pin|secret|mot de passe|argent|envo|compte|transfer|fcfa|franc|orange money|wave|lien|clique|gagn|frais|urgen|rembours|xaalis|yonnee|jox|\bfay|junni|leegi"
CONFIANCE_MIN = -0.4  # en dessous, la transcription est sans doute fausse : souvent du wolof pris pour du français

# Whisper écrit le wolof au son : on ramène les mots importants à leur orthographe habituelle
WOLOF = [(re.compile(motif, re.IGNORECASE), mot) for motif, mot in (
    (r"\b(?:di?|j)[oó](?:x|kh|q)\s?ma\b", "jox ma"),
    (r"\by[oó]nn?[eéè]{1,2}\s?ma\b", "yónnee ma"),
    (r"\b(?:kh|x)aa?li(?:ss?|ce)\b", "xaalis"),
    (r"\bl(?:[eéè]{1,2})gu?i\b", "léegi"),
)]
SOURCE = """la transcription d'un appel en cours, parfois mal transcrite. On y parle français, wolof ou un mélange des deux, \
et le wolof est écrit au son, avec des fautes. Repères : jox ma = donne-moi ; yónnee ma = envoie-moi ; wax ma = dis-moi ; \
xaalis = argent ; fay = payer ; léegi = maintenant ; dinaa la yónnee = je t'enverrai ; junni = 5 000 FCFA"""
# Le grand modèle d'abord : il comprend mieux le wolof écrit au son, et l'autre reste disponible pour les SMS
MODELES_APPEL = MODELES[::-1]


def harmoniser(texte):
    for motif, mot in WOLOF:
        texte = motif.sub(mot, texte)
    return texte


def cle_elevenlabs():
    return (os.getenv("ELEVENLABS_API_KEY") or "").strip()


def ecouter_elevenlabs(son, nom):
    """ElevenLabs comprend le wolof parlé, que Whisper prend souvent pour du français."""
    reponse = httpx.post("https://api.elevenlabs.io/v1/speech-to-text", headers={"xi-api-key": cle_elevenlabs()},
                         data={"model_id": "scribe_v3", "tag_audio_events": "false"},
                         files={"file": (nom, son)}, timeout=20)
    reponse.raise_for_status()
    return reponse.json()["text"]


def transcrire(client, son, nom="morceau.wav"):
    """Renvoie (texte, fiable)."""
    if cle_elevenlabs():
        try:
            return harmoniser(ecouter_elevenlabs(son, nom)), True
        except Exception as erreur:
            print("ElevenLabs indisponible, Whisper prend le relais :", type(erreur).__name__)
    reponse = client.audio.transcriptions.create(
        file=(nom, son),
        model="whisper-large-v3",
        temperature=0,
        response_format="verbose_json",
        # Aucun mot d'arnaque ici : Whisper peut recopier cette phrase quand il entend mal
        prompt="Allô, nanga def ? Maa ngi fi rekk, jërëjëf. Oui, d'accord, waaw, dégg naa. Bonjour, comment allez-vous ?",
    )
    notes = [s["avg_logprob"] for s in getattr(reponse, "segments", None) or []]
    return harmoniser(reponse.text), not notes or sum(notes) / len(notes) >= CONFIANCE_MIN


def juger(client, texte, fiable, historique):
    """Analyse l'appel après un nouveau passage. Renvoie (historique, résultat ou None)."""
    historique = (historique + " " + texte)[-HISTORIQUE_MAX:]
    if not re.search(MOTS, simplifier(texte)) and not reperer(texte)[0]:
        return historique, None
    resultat = analyser(client, historique, SOURCE, MODELES_APPEL)
    if resultat.verdict == "NORMAL" and not fiable:
        return historique, None  # ne pas rassurer sur un passage mal compris
    return historique, resultat
