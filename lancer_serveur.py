"""Démarre le serveur pour les appareils du même Wi-Fi."""
import secrets
import socket
from pathlib import Path

from dotenv import dotenv_values

ENV = Path(__file__).parent / ".env"
PORT = 8000


def assurer_cle(fichier=ENV):
    """Renvoie API_KEY. Si elle manque, l'ajoute à la fin de .env sans toucher au reste."""
    contenu = fichier.read_text(encoding="utf-8") if fichier.exists() else ""
    cle = dotenv_values(fichier).get("API_KEY") if contenu else None
    if not cle:
        cle = secrets.token_urlsafe(24)
        with fichier.open("a", encoding="utf-8") as f:
            f.write(("" if not contenu or contenu.endswith("\n") else "\n") + f"API_KEY={cle}\n")
    return cle


def adresse_locale():
    # Aucune donnée n'est envoyée : Windows indique seulement quelle carte réseau il utiliserait
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return None


def adresses(ip):
    return f"http://{ip}:{PORT}/sante", f"http://{ip}:{PORT}/sms?format=texte"


def main():
    import os

    import uvicorn

    cle = assurer_cle()
    os.environ["API_KEY"] = cle  # le serveur ne peut donc jamais s'ouvrir au réseau sans clé
    ip = adresse_locale()
    if ip is None:
        raise SystemExit("Aucun réseau trouvé : connectez le PC au Wi-Fi, puis relancez.")
    from serveur import app

    print("\n1. Vérifier la liaison, dans le navigateur du téléphone :")
    print(f"   {adresses(ip)[0]}")
    print("2. Adresse à saisir pour envoyer les SMS :")
    print(f"   {adresses(ip)[1]}")
    print("3. Clé à saisir, dans l'en-tête X-API-Key :")
    print(f"   {cle}")
    print("Ne partagez pas cette clé et ne montrez pas cette fenêtre.")
    print("Ctrl + C pour arrêter.\n")
    uvicorn.run(app, host="0.0.0.0", port=PORT)


if __name__ == "__main__":
    main()
