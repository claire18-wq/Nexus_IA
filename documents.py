import re
from pathlib import Path

DOSSIER = Path(__file__).parent / "document"


def lire(nom):
    return (DOSSIER / nom).read_text(encoding="utf-8")


def types_de_fraude():
    return "\n".join(ligne for ligne in lire("type_de_fraude.md").splitlines() if ligne.strip())


def contacts():
    """Numéros de service client, lus dans contacts_services.md : {"Orange Money": "1444", ...}"""
    trouves = dict(re.findall(r"^Service client ([\w ]+?) ?: ?(\d+)", lire("contacts_services.md"), re.MULTILINE))
    if not trouves:
        raise ValueError("aucun numéro de service client dans contacts_services.md")
    return trouves
