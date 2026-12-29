# Agent anti-fraude mobile money

Repère les arnaques au mobile money (Orange Money, Wave) dans un SMS ou un appel, au Sénégal.
Réponses possibles : FRAUDE, SUSPECT, NORMAL ou INDISPONIBLE (texte non vérifié).

## Installation (Windows, PowerShell)

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements-pc.txt

`requirements.txt` contient seulement les paquets du serveur en ligne.

Créer un fichier `.env`, jamais envoyé sur GitHub :

    GROQ_API_KEY=votre_cle
    ELEVENLABS_API_KEY=votre_cle   # facultatif : écoute des appels en wolof (accès Speech to Text)
    API_KEY=cle_du_serveur   # facultatif : exigée alors dans l'en-tête X-API-Key

## Utilisation

- Page web : `.venv\Scripts\python -m streamlit run app.py`
- Serveur SMS, sur ce PC seulement : `.venv\Scripts\python -m uvicorn serveur:app`
- Serveur SMS pour un téléphone du même Wi-Fi : `.venv\Scripts\python lancer_serveur.py`
- Écoute d'un appel au micro (téléphone en haut-parleur) : `.venv\Scripts\python ecoute.py`
- Un SMS dans le terminal : `.venv\Scripts\python analyser.py`
- Tests sans réseau : `.venv\Scripts\python -m unittest discover tests`

`POST /sms` avec `{"text": "..."}`, ou le SMS brut en `text/plain`, renvoie `voix` (oui ou non), `alerte`, `verdict` et `source`.
`GET /voix` renvoie `alerte.mp4`, à placer à la main dans le dossier.
Avec `POST /sms?format=texte`, la réponse est une alerte courte pour une notification (verdict, conseil, contact, début du SMS, explication), vide si le SMS est NORMAL ou INDISPONIBLE. Une réponse vide ne garantit donc pas que le SMS est sûr.
`GET /ecoute` est une page pour écouter un appel avec un deuxième téléphone, posé à côté du premier en haut-parleur. Elle envoie le son à `POST /appel` par passages de 15 secondes. Le micro du téléphone exige HTTPS.
`GET /sante` indique seulement que le serveur marche.

## Relier un téléphone

`lancer_serveur.py` crée une clé `API_KEY` dans `.env` si elle manque, puis affiche l'adresse et la clé à saisir.

- Le PC doit rester allumé, sur le même Wi-Fi que le téléphone.
- Si Windows le demande, autoriser Python sur les réseaux privés seulement.
- La liaison n'est pas chiffrée (HTTP) : ne jamais l'utiliser sur un Wi-Fi public.
- Tous les SMS envoyés au serveur partent chez Groq, numéros et codes masqués, y compris les messages privés.

## Mettre le serveur en ligne (Vercel)

1. Importer ce dépôt dans Vercel. `pyproject.toml` indique le serveur à lancer (`serveur:app`).
2. Avant de déployer, ajouter deux variables d'environnement : `GROQ_API_KEY`, et `API_KEY`, une clé d'au moins 24 caractères. Après un changement de variable, redéployer.
3. Ouvrir `https://<projet>.vercel.app/sante` : `configuration_complete` doit valoir `oui`.
4. Adresse à saisir dans le téléphone : `https://<projet>.vercel.app/sms?format=texte`, avec la clé dans l'en-tête `X-API-Key`.

- Sans clé valable dans sa configuration, le serveur en ligne refuse tous les SMS (erreur 503).
- La liaison est chiffrée (HTTPS). Les SMS passent par Vercel, puis partent chez Groq, numéros et codes masqués.
- La mémoire des réponses et la limite de 30 demandes par minute sont propres à chaque instance : en ligne, elles ne sont pas partagées et repartent à zéro.
- `GET /voix` répond 404 en ligne, car `alerte.mp4` n'est pas publié.

## Fonctionnement

1. `masquage.py` masque les numéros et les codes avant tout envoi de texte.
2. `verdict.py` interroge Groq (`gpt-oss-20b`, puis `gpt-oss-120b` en secours).
3. `signaux.py` applique des règles locales. Elles répondent seules si Groq est en panne, et un signe clair donne au moins SUSPECT.
4. Les numéros de service client viennent de `document/contacts_services.md`, jamais de l'IA.

## Limites

- L'agent peut se tromper : un verdict NORMAL n'est pas une garantie.
- Les textes masqués sont envoyés à Groq. L'audio des appels, non masqué, est envoyé à ElevenLabs si sa clé est présente, sinon à Groq. Prévenir l'interlocuteur avant d'écouter un appel.
- Les noms de personnes ne sont pas masqués.
- Appels : avec ElevenLabs, le wolof parlé est assez bien transcrit. Sans sa clé, Whisper (Groq) comprend le français mais très mal le wolof ; l'écoute signale alors les passages douteux.
- Écoute avec Groq seul : environ 33 minutes par jour avec l'offre gratuite. ElevenLabs a son propre quota mensuel.
- Le quota gratuit de Groq limite le nombre de messages par minute et par jour.
