import re

SEP = r"[\s.\-/()_]{0,3}"
CHIFFRES = rf"\+?\d(?:{SEP}\d){{3,}}"
# Numéro sénégalais (9 chiffres), avec ou sans indicatif 221
TELEPHONE = re.compile(rf"(?<!\d)(?:(?:\+|00)?{SEP}221{SEP})?[37]\d(?:{SEP}\d){{7}}(?!\d)")
CODE = re.compile(rf"(\b(?:code|pin|mot de passe)\b(?:\s|:|=|\bsecret\b|\bpin\b|\best\b|\bde confirmation\b)*){CHIFFRES}", re.IGNORECASE)
RESTE = re.compile(
    # Montant suivi de sa devise : conservé, car utile à la détection
    r"(?P<devise>(?<!\d)(?:\d{1,3}(?:[\s.]\d{3})+|\d{1,7})\s*(?:f\s?cfa|cfa|xof|francs?|f)\b)"
    rf"|(?P<verbe>\b(?:envo|renvo|transf|pay|pai|vers|rembours|dépos)\w*(?:[- ](?:moi|nous|lui|les|le))?\s+)(?P<montant>{CHIFFRES})"
    rf"|{CHIFFRES}", re.IGNORECASE)


def _remplacer(m):
    if m.group("devise"):
        return m.group()
    if m.group("montant"):
        return m.group("verbe") + "[MONTANT]"
    return "[CODE]"


def masquer(texte):
    """Masque les numéros et les codes avant l'envoi à un service externe."""
    texte = TELEPHONE.sub("[TELEPHONE]", texte)
    texte = CODE.sub(r"\1[CODE]", texte)
    return RESTE.sub(_remplacer, texte)
