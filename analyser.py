from verdict import analyser, creer_client

sms = input("Collez le SMS à analyser : ")
if sms.strip():
    resultat = analyser(creer_client(), sms)
    print("VERDICT :", resultat.verdict)
    print(resultat.message)
