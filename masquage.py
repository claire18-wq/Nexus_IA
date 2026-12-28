import re

SEP = r"[\s.\-/()_]{0,3}"
# Numéro sénégalais (9 chiffres), avec ou sans indicatif 221
TELEPHONE = re.compile(rf"(?<!\d)(?:(?:\+|00)?{SEP}221{SEP})?[37]\d(?:{SEP}\d){{7}}(?!\d)")
# Montant suivi de sa devise : conservé, car utile à la détection
MONTANT = r"(?<!\d)(?:\d{1,3}(?:[\s.]\d{3})+|\d{1,7})\s*(?:f\s?cfa|cfa|xof|francs?|f)\b"
# Toute autre suite d'au moins 4 chiffres : code, numéro, compte...
CHIFFRES = rf"\+?\d(?:{SEP}\d){{3,}}"
MONTANT_OU_CHIFFRES = re.compile(rf"(?P<montant>{MONTANT})|{CHIFFRES}", re.IGNORECASE)


def masquer(texte):
    """Masque les numéros et les codes avant l'envoi à un service externe."""
    texte = TELEPHONE.sub("[NUMERO]", texte)
    return MONTANT_OU_CHIFFRES.sub(lambda m: m.group() if m.group("montant") else "[NUMERO]", texte)
