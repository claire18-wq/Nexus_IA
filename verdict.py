import json
from masquage import masquer

VERDICTS = ("FRAUDE", "SUSPECT", "NORMAL")
INDISPONIBLE = "Analyse indisponible. N'envoyez pas d'argent et ne donnez aucun code avant d'avoir vérifié."
FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "analyse_fraude",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "verdict": {"type": "string", "enum": list(VERDICTS)},
                "message": {"type": "string"},
            },
            "required": ["verdict", "message"],
            "additionalProperties": False,
        },
    },
}
CONSIGNE_JSON = """

Réponds en JSON avec deux champs :
- "verdict" : FRAUDE, SUSPECT ou NORMAL ;
- "message" : le texte destiné à l'utilisateur, sans répéter le verdict.
"""


def analyser(client, consignes, texte):
    """Renvoie (verdict, message). Une panne ou une réponse illisible donne SUSPECT."""
    try:
        reponse = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[{"role": "system", "content": consignes + CONSIGNE_JSON},
                      {"role": "user", "content": masquer(texte)}],
            response_format=FORMAT,
        )
        donnees = json.loads(reponse.choices[0].message.content)
        verdict, message = donnees["verdict"], donnees["message"]
        if verdict not in VERDICTS or not isinstance(message, str):
            raise ValueError("verdict inconnu")
    except Exception as erreur:
        print("Analyse impossible :", type(erreur).__name__)
        return "SUSPECT", INDISPONIBLE
    return verdict, message.replace("*", "").strip()
