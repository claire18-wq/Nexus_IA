import streamlit as st

from signaux import alerte_wolof
from verdict import analyser, creer_client

client = creer_client()


def afficher(resultat, wolof=""):
    cadre = {"FRAUDE": st.error, "NORMAL": st.success}.get(resultat.verdict, st.warning)
    debut = f"**{wolof}**\n\n" if wolof else ""
    cadre(f"{debut}**{resultat.verdict}**\n\n{resultat.message}")


st.title("Agent anti-fraude mobile money")
if not st.session_state.get("accord"):
    st.write("Cet agent repère les arnaques au mobile money.")
    st.write("Les textes et les enregistrements que vous lui confiez sont analysés par Groq, un service situé à l'étranger. "
             "L'agent ne les enregistre pas. Les numéros sont masqués dans les textes, mais pas dans les enregistrements.")
    accepte = st.checkbox("Je suis d'accord")
    if st.button("Continuer", disabled=not accepte):
        st.session_state["accord"] = True
        st.rerun()
    st.stop()

sms = st.text_area("Collez le SMS à analyser")
if st.button("Analyser") and sms.strip():
    with st.spinner("Analyse en cours..."):
        resultat = analyser(client, sms)
    afficher(resultat, alerte_wolof(sms, resultat.verdict))

st.header("Analyser un appel")
fichier = st.file_uploader("Déposez l'enregistrement", type=["m4a", "mp4", "mp3", "wav", "ogg"])
if st.button("Analyser l'appel") and fichier:
    try:
        with st.spinner("Transcription en cours..."):
            texte = client.with_options(timeout=120).audio.transcriptions.create(
                file=(fichier.name, fichier.getvalue()),
                model="whisper-large-v3",
                language="fr",
            ).text
    except Exception as erreur:
        print("Transcription impossible :", type(erreur).__name__)
        st.warning("La transcription a échoué : l'appel n'a pas été analysé. Réessayez dans quelques minutes ou avec un fichier plus court.")
        st.stop()
    st.subheader("Transcription")
    st.write(texte)
    st.subheader("Analyse")
    if texte.strip():
        with st.spinner("Analyse en cours..."):
            afficher(analyser(client, texte, "la transcription d'un appel"))
    else:
        st.warning("Aucune parole reconnue : l'appel n'a pas été analysé.")
