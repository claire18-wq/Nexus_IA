from pathlib import Path

DOSSIER = Path(__file__).parent / "document"
# Seulement ce qui sert à juger un message : envoyer tous les documents épuise le quota Groq
UTILES = ("type_de_fraude.md", "regles_antifraudes.md", "contacts_services.md")


def charger_documents():
    """Texte des documents utiles, sans les lignes de sources."""
    textes = []
    for nom in UTILES:
        lignes = (DOSSIER / nom).read_text(encoding="utf-8").splitlines()
        textes.append("\n".join(l for l in lignes if l.strip() and not l.startswith("Source")))
    return "\n\n".join(textes)
