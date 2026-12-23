"""Affiche les messages qui circulent sur le réseau de la mini-usine.

Lancement, dans un deuxième terminal : python3 ecoute.py
Cet outil ne sait écouter que la mini-usine simulée par usine.py.
"""
import json
import socket
import time

PORT_ECOUTE = 8001


def decrire(octets):
    """Renvoie le texte du message, ou ses premiers octets s'il est illisible."""
    try:
        texte = octets.decode("utf-8").strip()
        if texte.isprintable():
            return texte
    except UnicodeDecodeError:
        pass
    # Un message TLS qui commence par 20 ou 22 sert à préparer le chiffrement.
    if octets[0] in (20, 22):
        return "(mise en place du chiffrement)"
    # Les 5 premiers octets ne sont qu'un en-tête, toujours presque identique.
    return "ILLISIBLE  " + octets[5:17].hex(" ") + " ..."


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
                message = decrire(bytes.fromhex(copie["octets"]))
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
