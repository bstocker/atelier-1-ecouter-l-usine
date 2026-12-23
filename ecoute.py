"""Affiche les messages qui circulent sur le réseau de la mini-usine.

Lancement, dans un deuxième terminal : python3 ecoute.py
Cet outil ne sait écouter que la mini-usine simulée par usine.py.
"""
import json
import socket
import time

PORT_ECOUTE = 8001


def decrire(message):
    """Raccourcit le code chiffré, trop long pour tenir à l'écran."""
    debut, separateur, code_chiffre = message.partition("code_chiffre=")
    if not separateur:
        return message
    return f"{debut}code=ILLISIBLE ({code_chiffre[:12]}...)"


def ecouter():
    try:
        connexion = socket.create_connection(("127.0.0.1", PORT_ECOUTE))
    except OSError:
        raise SystemExit(
            "La mini-usine ne répond pas. "
            "Lancez d'abord python3 usine.py dans un autre terminal."
        )
    print("Écoute du réseau de la mini-usine. Pour arrêter : Ctrl + C\n")
    print("HEURE     DE            VERS          MESSAGE")
    try:
        with connexion, connexion.makefile("r", encoding="utf-8") as copies:
            for ligne in copies:
                copie = json.loads(ligne)
                message = decrire(copie["message"])
                heure = time.strftime("%H:%M:%S")
                print(f"{heure}  {copie['de']}  {copie['vers']}  {message}", flush=True)
    except OSError:
        pass
    print("\nLa mini-usine s'est arrêtée : il n'y a plus rien à écouter.")


if __name__ == "__main__":
    try:
        ecouter()
    except KeyboardInterrupt:
        print("\nÉcoute terminée.")
