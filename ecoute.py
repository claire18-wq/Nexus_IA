import io
import queue
import wave

import sounddevice as sd

from transcription import cle_elevenlabs, juger, transcrire
from verdict import creer_client

RATE = 16000
DUREE = 20  # l'offre gratuite de Groq permet 100 transcriptions par jour : environ 33 minutes d'écoute
SILENCE = 50  # niveau sonore sous lequel un morceau n'est pas envoyé


def biper(duree):
    try:
        import winsound
        winsound.Beep(1000, duree)
    except (ImportError, RuntimeError):
        print("\a", end="")


def est_silence(audio):
    valeurs = memoryview(audio).cast("h")
    return not len(valeurs) or (sum(v * v for v in valeurs) / len(valeurs)) ** 0.5 < SILENCE


def en_wav(audio):
    tampon = io.BytesIO()
    with wave.open(tampon, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(audio)
    return tampon.getvalue()


def traiter(client, audio, historique):
    """Analyse un morceau. Renvoie (historique, verdict ou None)."""
    if est_silence(audio):
        return historique, None
    try:
        texte, fiable = transcrire(client, en_wav(audio))
    except Exception as erreur:
        print("Morceau non transcrit, restez prudent :", type(erreur).__name__)
        return historique, None
    print("Entendu :", texte)
    if not fiable:
        print("(Passage mal compris, peut-être du wolof : ne vous fiez pas à l'absence d'alerte.)")
    historique, resultat = juger(client, texte, fiable, historique)
    if resultat is None:
        return historique, None
    print("VERDICT :", resultat.verdict)
    print(resultat.message)
    return historique, resultat.verdict


def main():
    client = creer_client()
    morceaux = queue.Queue()
    service = "ElevenLabs (ou Groq en secours)" if cle_elevenlabs() else "Groq"
    print(f"Le son de l'appel est envoyé à {service} pour être transcrit : prévenez votre interlocuteur.")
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
