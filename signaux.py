"""Signes d'arnaque repérés sur l'ordinateur, sans IA ni internet."""
import re
import unicodedata

# « je t'envoie 5000 » ou « je te donne le code » n'est pas une demande
PAS_MOI = r"(?<!t')(?<!\bte )(?<!\bvous )(?<!\blui )(?<!\bje )(?<!\bj')"
DONNER = (r"(?:donne[zr]?|envoie|envoye[zr]|communique[zr]?|reponds|repondre|repondez|transmets|transmettez|transmettre"
          r"|partage[zr]?|dites|dis|fournissez|fournir|confirme[zr]?|yonnee|joxe?|wax)")
PAYER = r"(?:envoie|envoye[zr]|paie|paye[zr]?|verse[zr]?|depose[zr]?|transfere[zr]?|yonnee)"
RENDRE = r"(?:renvoie|renvoye[zr]|rembourse[zr]?|retourne[zr]?|rendre|rends)"
SECRET = (r"\b(?:code|pin|mot de passe|identifiants?)\b"
          r"(?! (?:du |de la |de l'|de )?(?:portail|porte|immeuble|wifi|postal|promo|reduction))")
ARGENT = r"(?:\d[\d .]{2,}|\bargent\b|\bfcfa\b|\bfrancs?\b|\bxaalis\b)"
URGENCE = r"\b(?:vite|urgent|urgence|tout de suite|immediatement|gaaw\w*|leegi|nouveau numero|perdu mon telephone)\b"
AGIR = r"\b(?:cliquez|appelez|rappelez|repondez|confirmez|validez|connectez|envoyez)\b"
LIEN = r"(?:https?://|www\.)"

# « Ne donnez jamais votre code » et « bul joxe sa code » sont des conseils, pas des demandes
CONSEIL = re.compile(
    rf"\b(?:ne |n')(?:(?:le|la|les|l'|vous|me) ?)?{DONNER}\b(?=[^.!?\n]*\b(?:jamais|pas|aucun|personne)\b)[^.!?\n,;]*"
    rf"|\bne jamais {DONNER}\b[^.!?\n,;]*|\bbul \w+[^.!?\n,;]*")
PARTICIPE = re.compile(r"\b(?:donn|envoy|partag|confirm|communiqu|pay|vers|dépos|transfér|rembours|retourn)ée?s?\b")

REGLES = [(verdict, indice, re.compile(motif, re.DOTALL)) for verdict, indice, motif in (
    ("FRAUDE", "on vous demande un code ou un mot de passe",
     rf"{PAS_MOI}\b{DONNER}\b[^.!?\n]{{0,50}}{SECRET}"),
    ("FRAUDE", "on vous demande un code ou un mot de passe",
     rf"{SECRET}.{{0,90}}\b{DONNER}[- ](?:le|moi|nous)\b"),
    ("FRAUDE", "on vous demande de payer pour recevoir un gain",
     rf"\b(?:gagne|tirage|loterie|tombola|felicitations)\b.{{0,160}}{PAS_MOI}\b{PAYER}\b[^.!?\n]{{0,40}}{ARGENT}"),
    ("SUSPECT", "on vous annonce un gain et on vous pousse à agir",
     rf"(?=.*\bavez (?:ete tire|gagne)\b)(?=.*(?:{AGIR}|{LIEN}))"),
    ("SUSPECT", "on vous demande de l'argent en urgence",
     rf"(?=.*{PAS_MOI}\b{PAYER}\b[^.!?\n]{{0,40}}{ARGENT})(?=.*{URGENCE})"),
    ("SUSPECT", "on vous demande de renvoyer de l'argent",
     rf"(?=.*\b(?:erreur|trompe)\b)(?=.*{PAS_MOI}\b{RENDRE}\b)(?=.*{ARGENT})"),
    ("SUSPECT", "on vous demande de payer des frais à l'avance",
     rf"{PAS_MOI}\b{PAYER}\b[^.!?\n]{{0,40}}(?<!sans )\bfrais (?:de |d')"),
    ("SUSPECT", "on vous menace de bloquer votre compte",
     rf"(?=.*\bcompte\b[^.!?\n]{{0,40}}\b(?:suspendu|bloque|ferme|desactive)\b)(?=.*(?:{AGIR}|{LIEN}))"),
    ("SUSPECT", "un lien vous demande vos informations de compte",
     rf"(?=.*{LIEN})(?=.*\b(?:compte|code|identifiants?|mot de passe)\b)(?=.*{AGIR})"),
)]


def simplifier(texte):
    """Minuscules, sans accents, apostrophes droites."""
    texte = unicodedata.normalize("NFD", texte.lower().replace("’", "'"))
    return "".join(c for c in texte if unicodedata.category(c) != "Mn")


def reperer(texte):
    """Renvoie (verdict, indices). Le verdict vaut None si aucun signe n'est repéré."""
    texte = PARTICIPE.sub(" ", unicodedata.normalize("NFC", texte.lower()))
    texte = CONSEIL.sub(" ", simplifier(texte))
    trouves = [(verdict, indice) for verdict, indice, regle in REGLES if regle.search(texte)]
    if not trouves:
        return None, []
    verdict = "FRAUDE" if any(v == "FRAUDE" for v, _ in trouves) else "SUSPECT"
    return verdict, list(dict.fromkeys(indice for _, indice in trouves))


# Validée par le responsable du projet
PHRASE_WOLOF = "Moytul ! Message bii mën na doon naxaate. Bul yónnee xaalis, bul joxe sa code."


def est_wolof(texte):
    """Un mot wolof sûr, ou deux mots courts qui pourraient aussi être des noms propres."""
    texte = simplifier(texte)
    return bool(re.search(r"\b(?:xaalis|khaa?liss?|yonnee|yonn?ee? ma|jox ma|di?o(?:x|kh) ?ma|jerejef|nanga def)\b", texte)
                or len(set(re.findall(r"\b(?:dama|sama|ngir|maa ngi|dafa|dinaa|leegi|legui)\b", texte))) >= 2)


def alerte_wolof(texte, verdict):
    """Phrase à afficher en premier pour un SMS dangereux en wolof, sinon texte vide."""
    return PHRASE_WOLOF if verdict in ("FRAUDE", "SUSPECT") and est_wolof(texte) else ""
