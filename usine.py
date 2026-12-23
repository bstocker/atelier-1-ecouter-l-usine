"""Mini-usine simulée : trois équipements qui échangent des messages.

Lancement : python3 usine.py
Les étudiants n'ont pas besoin de lire ni de modifier ce fichier.

    écran opérateur ──┐
                      ├── switch ── automate ── convoyeur
    supervision ──────┘      │
                             └── port d'écoute (utilisé par ecoute.py)

Le réseau est simulé dans ce programme et les adresses sont fictives.
Avec « chiffrement = oui », seul le code opérateur est chiffré : le reste des
messages doit rester lisible pour pouvoir diagnostiquer une panne.
"""
import configparser
import hashlib
import hmac
import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DOSSIER = Path(__file__).parent
PORT_PAGE = 8000
PORT_ECOUTE = 8001

AUTOMATE = "192.168.1.10"
ECRAN = "192.168.1.20"
SUPERVISION = "192.168.1.30"

PERIODE_SUPERVISION = 5  # secondes


# --- Réglages ---------------------------------------------------------------

def lire_reglages():
    """Renvoie (vitesse, code, chiffrement). Lève ValueError si c'est incorrect."""
    config = configparser.ConfigParser(interpolation=None)
    try:
        config.read_string((DOSSIER / "reglages.ini").read_text(encoding="utf-8"))
        vitesse = int(config["convoyeur"]["vitesse"])
        code = config["convoyeur"]["code_operateur"].strip()
        chiffrement = config["reseau"]["chiffrement"].strip().lower()
    except (OSError, KeyError, ValueError, configparser.Error):
        raise ValueError(
            "Le fichier reglages.ini contient une erreur. "
            "Vérifiez les lignes vitesse, code_operateur et chiffrement."
        ) from None
    if not 1 <= vitesse <= 10:
        raise ValueError("La vitesse doit être un nombre entier de 1 à 10.")
    if chiffrement not in ("oui", "non"):
        raise ValueError("Le réglage chiffrement doit être « oui » ou « non ».")
    return vitesse, code, chiffrement == "oui"


class Reglages:
    """Relit reglages.ini à chaque accès et garde les derniers réglages corrects."""

    def __init__(self):
        self.valeurs = (1, "", False)
        self.erreur = ""

    def lire(self):
        try:
            self.valeurs = lire_reglages()
            self.erreur = ""
        except ValueError as erreur:
            self.erreur = str(erreur)
        return self.valeurs


reglages = Reglages()


# --- Automate et convoyeur --------------------------------------------------

class Convoyeur:
    """Le convoyeur dépose « vitesse » pièces toutes les 10 secondes."""

    def __init__(self):
        self.verrou = threading.Lock()
        self.en_marche = True
        self.pieces = 0.0
        self.vitesse = 1
        self.code = ""
        self.dernier_calcul = time.monotonic()

    def _actualiser(self):
        maintenant = time.monotonic()
        if self.en_marche:
            self.pieces += (maintenant - self.dernier_calcul) * self.vitesse / 10
        self.dernier_calcul = maintenant
        self.vitesse, self.code, _ = reglages.lire()

    def etat(self):
        with self.verrou:
            self._actualiser()
            return {
                "en_marche": self.en_marche,
                "pieces": int(self.pieces),
                "vitesse": self.vitesse,
                "protege": bool(self.code),
                "chiffrement": reglages.valeurs[2],
                "erreur": reglages.erreur,
            }

    def commander(self, marche, code):
        """Renvoie True si l'ordre est accepté."""
        with self.verrou:
            self._actualiser()
            if self.code and code != self.code:
                return False
            self.en_marche = marche
            return True


convoyeur = Convoyeur()


# Clé secrète connue de l'écran opérateur et de l'automate seulement.
# Elle change à chaque démarrage et n'est jamais envoyée sur le réseau.
CLE_CHIFFREMENT = secrets.token_bytes(32)
CLE_SIGNATURE = secrets.token_bytes(32)
TAILLE_CODE = 200  # Tous les codes chiffrés ont la même longueur.


def _masquer(octets, numero):
    masque = hashlib.shake_256(CLE_CHIFFREMENT + numero).digest(len(octets))
    return bytes(a ^ b for a, b in zip(octets, masque))


def _signer(ordre, contenu):
    return hmac.digest(CLE_SIGNATURE, ordre.encode() + contenu, "sha256")


def chiffrer_code(ordre, code):
    """Chiffre le code. Le résultat est différent à chaque envoi."""
    numero = secrets.token_bytes(16)
    contenu = numero + _masquer(code.encode().ljust(TAILLE_CODE), numero)
    return (contenu + _signer(ordre, contenu)).hex()


numeros_deja_vus = set()


def dechiffrer_code(ordre, texte):
    """Renvoie le code, ou None si le message est faux ou a déjà servi."""
    octets = bytes.fromhex(texte)
    contenu, signature = octets[:-32], octets[-32:]
    numero = contenu[:16]
    if not hmac.compare_digest(signature, _signer(ordre, contenu)):
        return None
    if numero in numeros_deja_vus:
        return None
    numeros_deja_vus.add(numero)
    return _masquer(contenu[16:], numero).decode().rstrip()


def automate_repond(message):
    """Traite un message reçu par l'automate et renvoie sa réponse."""
    if message == "question=ETAT":
        return decrire_etat()
    ordre, code = message.split(" ", 1)
    nom, _, valeur = code.partition("=")
    if nom == "code_chiffre":
        valeur = dechiffrer_code(ordre, valeur)
    if valeur is not None and convoyeur.commander(ordre == "ordre=DEMARRER", valeur):
        return "resultat=EXECUTE " + decrire_etat()
    return "resultat=REFUSE motif=CODE_INCORRECT " + decrire_etat()


def decrire_etat():
    etat = convoyeur.etat()
    marche = "EN_MARCHE" if etat["en_marche"] else "ARRETE"
    return f"etat={marche} pieces={etat['pieces']}"


# --- Réseau -----------------------------------------------------------------

class PortEcoute:
    """Reçoit une copie de tout ce qui traverse le switch (« port miroir »)."""

    def __init__(self):
        self.verrou = threading.Lock()
        self.clients = []
        self.serveur = socket.create_server(("127.0.0.1", PORT_ECOUTE))
        threading.Thread(target=self._accueillir, daemon=True).start()

    def _accueillir(self):
        while True:
            client, _ = self.serveur.accept()
            client.settimeout(1)
            with self.verrou:
                self.clients.append(client)

    def copier(self, source, destination, message):
        copie = {"de": source, "vers": destination, "message": message}
        ligne = json.dumps(copie).encode() + b"\n"
        with self.verrou:
            for client in self.clients[:]:
                try:
                    client.sendall(ligne)
                except OSError:
                    self.clients.remove(client)
                    client.close()


class Liaison:
    """Liaison entre un équipement et l'automate, à travers le switch."""

    def __init__(self, adresse, port_ecoute):
        self.adresse = adresse
        self.port_ecoute = port_ecoute

    def demander(self, message):
        """Envoie un message à l'automate et renvoie sa réponse."""
        self.port_ecoute.copier(self.adresse, AUTOMATE, message)
        reponse = automate_repond(message)
        self.port_ecoute.copier(AUTOMATE, self.adresse, reponse)
        return reponse


def superviser(liaison):
    """La supervision demande régulièrement l'état du convoyeur."""
    while True:
        liaison.demander("question=ETAT")
        time.sleep(PERIODE_SUPERVISION)


# --- Écran opérateur (page web) ---------------------------------------------

class Page(BaseHTTPRequestHandler):
    liaison = None  # Liaison de l'écran opérateur vers l'automate.

    def _repondre(self, statut, contenu, type_contenu="application/json"):
        self.send_response(statut)
        self.send_header("Content-Type", type_contenu + "; charset=utf-8")
        self.send_header("Content-Length", str(len(contenu)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(contenu)

    def do_GET(self):
        if self.path == "/etat":
            # Lu directement, pour ne pas noyer l'écoute sous les messages.
            self._repondre(200, json.dumps(convoyeur.etat()).encode())
        elif self.path.split("?")[0] == "/":
            self._repondre(200, (DOSSIER / "page.html").read_bytes(), "text/html")
        else:
            self._repondre(404, b"{}")

    def do_POST(self):
        if self.path != "/commande":
            self._repondre(404, b"{}")
            return
        try:
            taille = int(self.headers.get("Content-Length", 0))
            ordre = json.loads(self.rfile.read(taille))
            marche, code = bool(ordre["marche"]), str(ordre["code"])
        except (ValueError, KeyError, TypeError):
            self._repondre(400, b"{}")
            return
        code = "".join(c for c in code if c.isprintable())[:50].strip()
        nom = "DEMARRER" if marche else "ARRETER"
        ordre = f"ordre={nom}"
        if reglages.lire()[2]:
            message = f"{ordre} code_chiffre={chiffrer_code(ordre, code)}"
        else:
            message = f"{ordre} code={code}"
        reponse = self.liaison.demander(message)
        accepte = reponse.startswith("resultat=EXECUTE")
        print("Ordre", nom, "exécuté" if accepte else "REFUSÉ")
        self._repondre(200 if accepte else 403, b"{}")

    def log_message(self, *args):
        pass  # Garde le terminal lisible.


if __name__ == "__main__":
    try:
        serveur = ThreadingHTTPServer(("127.0.0.1", PORT_PAGE), Page)
        port_ecoute = PortEcoute()
    except OSError:
        raise SystemExit("La mini-usine tourne déjà dans un autre terminal.")
    Page.liaison = Liaison(ECRAN, port_ecoute)
    threading.Thread(
        target=superviser, args=(Liaison(SUPERVISION, port_ecoute),), daemon=True
    ).start()
    print("La mini-usine est démarrée.")
    print("Ouvrez-la avec le bouton « Open in Browser », ou depuis l'onglet PORTS.")
    print("Pour l'éteindre : Ctrl + C")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nLa mini-usine est éteinte.")
