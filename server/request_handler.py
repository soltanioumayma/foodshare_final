import json
import logging
import queue

from server.stock_manager import traiter_demande, consulter_stocks
from utils.stats import calculer_statistiques

log = logging.getLogger("foodshare")

request_queue = queue.Queue()

TIMEOUT_CLIENT = 10
TAILLE_MAX_DEMANDE = 65536


def _envoyer(client_socket, reponse):
    message = json.dumps(reponse, ensure_ascii=False) + "\n"
    client_socket.sendall(message.encode("utf-8"))


def handle_client(client_socket, address):

    log.info("Nouvelle connexion : %s", address)

    try:
        client_socket.settimeout(TIMEOUT_CLIENT)

        with client_socket.makefile("r", encoding="utf-8") as fichier:
            ligne = fichier.readline(TAILLE_MAX_DEMANDE)

        if not ligne:
            client_socket.close()
            return

        demande = json.loads(ligne)

        if not isinstance(demande, dict):
            raise ValueError("La demande doit etre un objet JSON")

        request_queue.put((demande, client_socket))
        log.info("Demande ajoutee a la file d'attente (%s).", address)

    except Exception as erreur:
        log.warning("Erreur de reception (%s) : %s", address, erreur)

        try:
            _envoyer(client_socket, {"erreur": "Demande invalide"})
        except OSError:
            pass

        client_socket.close()


def worker():

    while True:

        demande, client_socket = request_queue.get()

        try:
            action = demande.get("action", "demande")

            if action == "demande":
                resultat = traiter_demande(
                    demande.get("association"),
                    demande.get("produit"),
                    demande.get("quantite"),
                )
                reponse = {"resultat": resultat}
                log.info("Demande traitee : %s", resultat)

            elif action == "stock":
                reponse = {"stock": consulter_stocks()}

            elif action == "statistiques":
                reponse = {"statistiques": calculer_statistiques(consulter_stocks())}

            else:
                reponse = {"erreur": f"Action inconnue : {action}"}

            _envoyer(client_socket, reponse)

        except Exception as erreur:
            log.exception("Erreur de traitement : %s", erreur)

            try:
                _envoyer(client_socket, {"erreur": "Impossible de traiter la demande"})
            except OSError:
                pass

        finally:
            client_socket.close()
            request_queue.task_done()
