import json
from masquage import masquer

VERDICTS = ("FRAUDE", "SUSPECT", "NORMAL")
INDISPONIBLE = "INDISPONIBLE"
MESSAGE_INDISPONIBLE = "Analyse indisponible. N'envoyez pas d'argent et ne donnez aucun code avant d'avoir vérifié."
CONSIGNE_JSON = """

Réponds uniquement par un objet JSON avec deux champs :
- "verdict" : FRAUDE (signes d'arnaque clairs), SUSPECT (doute) ou NORMAL (aucun signe inquiétant) ;
- "message" : texte court et simple destiné à l'utilisateur, avec les indices repérés puis ce qu'il doit faire, sans répéter le verdict.
"""

REPONSE_MAL_FORMEE = ("output_parse_failed", "json_validate_failed")


def demander(client, consignes, texte):
    """Un appel à Groq, renvoie (verdict, message)."""
    # Pas de response_format : le JSON imposé par Groq échoue souvent (output_parse_failed)
    reponse = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[{"role": "system", "content": consignes + CONSIGNE_JSON},
                  {"role": "user", "content": masquer(texte)}],
    )
    contenu = reponse.choices[0].message.content or ""
    donnees = json.loads(contenu[contenu.find("{"):contenu.rfind("}") + 1])
    verdict, message = donnees["verdict"], donnees["message"]
    if verdict not in VERDICTS or not isinstance(message, str):
        raise ValueError("verdict inconnu")
    return verdict, message.replace("*", "").strip()


def code_erreur(erreur):
    corps = getattr(erreur, "body", None)
    corps = corps if isinstance(corps, dict) else {}
    detail = corps.get("error", corps)
    return detail.get("code") if isinstance(detail, dict) else None


def analyser(client, consignes, texte):
    """Renvoie (verdict, message). Une panne ou une réponse illisible donne INDISPONIBLE.

    Une réponse mal formée est redemandée une fois. Les coupures réseau et les
    limites de débit sont déjà relancées par le client Groq.
    """
    for essai in range(2):
        try:
            return demander(client, consignes, texte)
        except Exception as erreur:
            print("Analyse impossible :", type(erreur).__name__)
            mal_formee = isinstance(erreur, (ValueError, KeyError, TypeError)) or code_erreur(erreur) in REPONSE_MAL_FORMEE
            if not mal_formee:
                break
    return INDISPONIBLE, MESSAGE_INDISPONIBLE
