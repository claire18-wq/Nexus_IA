import io
import queue
import re
import wave

import sounddevice as sd

from signaux import reperer, simplifier
from verdict import analyser, creer_client

RATE = 16000
DUREE = 10
SILENCE = 50  # niveau sonore sous lequel un morceau n'est pas envoyé
MOTS = r"code|pin|secret|mot de passe|argent|envo|compte|transfer|fcfa|franc|orange money|wave|lien|clique|gagn|frais|urgen|rembours|xaalis|yonnee"


def biper(duree):
    try:
        import winsound
        winsound.Beep(1000, duree)
    except (ImportError, RuntimeError):
        print("\a", end="")


def est_silence(audio):
    valeurs = memoryview(audio).cast("h")
    return not len(valeurs) or (sum(v * v for v in valeurs) / len(valeurs)) ** 0.5 < SILENCE


def transcrire(client, audio):
    tampon = io.BytesIO()
    with wave.open(tampon, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(audio)
    return client.audio.transcriptions.create(
        file=("morceau.wav", tampon.getvalue()),
        model="whisper-large-v3",
        language="fr",
        temperature=0,
        prompt="Appel téléphonique au Sénégal. Orange Money, Wave, FCFA.",
    ).text


def traiter(client, audio, historique):
    """Analyse un morceau. Renvoie (historique, verdict ou None)."""
    if est_silence(audio):
        return historique, None
    try:
        texte = transcrire(client, audio)
    except Exception as erreur:
        print("Morceau non transcrit, restez prudent :", type(erreur).__name__)
        return historique, None
    print("Entendu :", texte)
    historique = (historique + " " + texte)[-6000:]
    if not re.search(MOTS, simplifier(texte)) and not reperer(texte)[0]:
        return historique, None
    resultat = analyser(client, historique, "la transcription d'un appel en cours, parfois mal transcrite")
    print("VERDICT :", resultat.verdict)
    print(resultat.message)
    return historique, resultat.verdict


def main():
    client = creer_client()
    morceaux = queue.Queue()
    print("L'appel est envoyé à Groq pour être transcrit : prévenez votre interlocuteur.")
    print("J'écoute... (Ctrl + C pour arrêter)")
    historique = ""
    # Le micro enregistre sans interruption pendant que les analyses se font
    with sd.RawInputStream(samplerate=RATE, blocksize=DUREE * RATE, channels=1, dtype="int16",
                           callback=lambda donnees, *_: morceaux.put(bytes(donnees))):
        while True:
            try:
                audio = morceaux.get(timeout=1)
            except queue.Empty:
                continue
            historique, verdict = traiter(client, audio, historique)
            if verdict == "FRAUDE":
                biper(1500)
                print("ALERTE : raccrochez, ne donnez aucun code !")
                break
            if verdict == "SUSPECT":
                biper(300)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Écoute arrêtée.")
