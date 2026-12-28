import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

with open("appel.mp4", "rb") as audio:    resultat = client.audio.transcriptions.create(
        file=audio,
        model="whisper-large-v3",
        language="fr",
    )

print(resultat.text)