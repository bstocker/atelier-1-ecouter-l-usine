"""Mini-usine simulée : trois équipements qui échangent des messages.

Lancement : python3 usine.py
Les étudiants n'ont pas besoin de lire ni de modifier ce fichier.

    écran opérateur ──┐
                      ├── switch ── automate ── convoyeur
    supervision ──────┘      │
                             └── port d'écoute (utilisé par ecoute.py)

Le réseau est simulé dans ce programme : les adresses sont fictives. Les
messages, eux, sont de vrais octets, et le chiffrement est du vrai TLS.
"""
import configparser
import json
import secrets
import socket
import ssl
import sys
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


def automate_repond(message):
    """Traite un message reçu par l'automate et renvoie sa réponse."""
    if message == "question=ETAT":
        etat = convoyeur.etat()
        marche = "EN_MARCHE" if etat["en_marche"] else "ARRETE"
        return f"etat={marche} pieces={etat['pieces']}"
    ordre, _, code = message.partition(" code=")
    if ordre not in ("ordre=DEMARRER", "ordre=ARRETER"):
        return "reponse=INCONNU"
    accepte = convoyeur.commander(ordre == "ordre=DEMARRER", code)
    return "reponse=ACCEPTE" if accepte else "reponse=REFUSE"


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

    def copier(self, source, destination, octets):
        copie = {"de": source, "vers": destination, "octets": octets.hex()}
        ligne = json.dumps(copie).encode() + b"\n"
        with self.verrou:
            for client in self.clients[:]:
                try:
                    client.sendall(ligne)
                except OSError:
                    self.clients.remove(client)
                    client.close()


# Clé secrète connue de l'automate, de l'écran et de la supervision seulement.
# Elle change à chaque démarrage et n'est jamais envoyée sur le réseau.
CLE = secrets.token_bytes(32)


def contexte_tls(cote_automate):
    if cote_automate:
        contexte = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        contexte.set_psk_server_callback(lambda identite: CLE)
        contexte.num_tickets = 0
    else:
        contexte = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        contexte.check_hostname = False
        contexte.verify_mode = ssl.CERT_NONE  # La clé partagée remplace le certificat.
        contexte.set_psk_client_callback(lambda indice: ("usine", CLE))
    contexte.minimum_version = ssl.TLSVersion.TLSv1_3
    return contexte


class Liaison:
    """Liaison permanente entre un équipement et l'automate, à travers le switch."""

    def __init__(self, adresse, port_ecoute):
        self.adresse = adresse
        self.port_ecoute = port_ecoute
        self.verrou = threading.Lock()
        self.prise = None
        self.flux = None
        self.chiffree = False

    def demander(self, message):
        """Envoie un message à l'automate et renvoie sa réponse."""
        with self.verrou:
            chiffrement = reglages.lire()[2]
            if self.prise is None or chiffrement != self.chiffree:
                self._ouvrir(chiffrement)
            self.flux.write(message.encode() + b"\n")
            self.flux.flush()
            return self.flux.readline().decode().strip()

    def _ouvrir(self, chiffrement):
        if self.prise is not None:
            self.flux.close()
            self.prise.close()
        prise, switch_a = socket.socketpair()
        switch_b, prise_automate = socket.socketpair()
        for args in (
            (self._transmettre, switch_a, switch_b, self.adresse, AUTOMATE),
            (self._transmettre, switch_b, switch_a, AUTOMATE, self.adresse),
            (self._automate, prise_automate, chiffrement),
        ):
            threading.Thread(target=args[0], args=args[1:], daemon=True).start()
        if chiffrement:
            prise = contexte_tls(False).wrap_socket(prise)
        self.prise, self.flux = prise, prise.makefile("rwb")
        self.chiffree = chiffrement

    def _transmettre(self, entree, sortie, source, destination):
        """Le switch : fait suivre les octets et en copie un exemplaire."""
        try:
            while octets := entree.recv(65536):
                self.port_ecoute.copier(source, destination, octets)
                sortie.sendall(octets)
        except OSError:
            pass
        try:
            sortie.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    @staticmethod
    def _automate(prise, chiffrement):
        try:
            if chiffrement:
                prise = contexte_tls(True).wrap_socket(prise, server_side=True)
            with prise, prise.makefile("rwb") as flux:
                for ligne in flux:
                    flux.write(automate_repond(ligne.decode().strip()).encode() + b"\n")
                    flux.flush()
        except OSError:
            pass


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
        reponse = self.liaison.demander(f"ordre={nom} code={code}")
        accepte = reponse == "reponse=ACCEPTE"
        print("Ordre", nom, "accepté" if accepte else "REFUSÉ")
        self._repondre(200 if accepte else 403, b"{}")

    def log_message(self, *args):
        pass  # Garde le terminal lisible.


if __name__ == "__main__":
    if sys.version_info < (3, 13) or not ssl.HAS_PSK:
        raise SystemExit("Cet atelier demande Python 3.13. Lancez-le dans Codespaces.")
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
