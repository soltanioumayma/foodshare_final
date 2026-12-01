

import json
import math
import os
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STOCK_FILE = BASE_DIR / "data" / "stocks.json"
HISTORY_FILE = BASE_DIR / "data" / "historique.jsonl"
INITIAL_FILE = BASE_DIR / "data" / "stocks_initial.json"

stock_lock = threading.Lock()


class _VerrouFichier:

    def __init__(self, chemin):
        self.chemin = chemin
        self.fichier = None

    def __enter__(self):
        self.fichier = open(self.chemin, "a+")
        if os.name == "nt":
            import msvcrt
            self.fichier.seek(0)
            while True:
                try:
                    msvcrt.locking(self.fichier.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    time.sleep(0.05)
        else:
            import fcntl
            fcntl.flock(self.fichier, fcntl.LOCK_EX)
        return self

    def __exit__(self, *args):
        try:
            if os.name == "nt":
                import msvcrt
                self.fichier.seek(0)
                msvcrt.locking(self.fichier.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fichier, fcntl.LOCK_UN)
        finally:
            self.fichier.close()


@contextmanager
def _verrou():
    with stock_lock:
        with _VerrouFichier(str(STOCK_FILE) + ".lock"):
            yield


def _lire_stocks():
    with open(STOCK_FILE, "r", encoding="utf-8") as fichier:
        return json.load(fichier)


def _ecrire_stocks(stocks):
    temporaire = str(STOCK_FILE) + ".tmp"
    with open(temporaire, "w", encoding="utf-8") as fichier:
        json.dump(stocks, fichier, indent=4, ensure_ascii=False)
        fichier.flush()
        os.fsync(fichier.fileno())
    os.replace(temporaire, STOCK_FILE)


def _historiser(association, produit, quantite, statut, message):
    ligne = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "association": association,
        "produit": produit,
        "quantite": quantite,
        "statut": statut,
        "message": message,
    }
    with open(HISTORY_FILE, "a", encoding="utf-8") as fichier:
        fichier.write(json.dumps(ligne, ensure_ascii=False) + "\n")


def _valider_quantite(quantite):
    if isinstance(quantite, bool) or not isinstance(quantite, (int, float)):
        return None, "Refus : quantité invalide"
    if not math.isfinite(quantite) or quantite <= 0:
        return None, "Refus : quantité invalide"
    if quantite != int(quantite):
        return None, "Refus : la quantité doit être un nombre entier"
    return int(quantite), None


def consulter_stocks():
    with _verrou():
        return _lire_stocks()


def consulter_historique(limite=None):
    with _verrou():
        if not HISTORY_FILE.exists():
            return []
        with open(HISTORY_FILE, "r", encoding="utf-8") as fichier:
            lignes = [json.loads(l) for l in fichier if l.strip()]
    return lignes[-limite:] if limite else lignes


def valider_demande(association, produit, quantite):
    if not isinstance(association, str) or not association.strip():
        return None, None, None, "Refus : nom d'association invalide"
    if not isinstance(produit, str) or not produit.strip():
        return None, None, None, "Refus : produit invalide"
    quantite, erreur = _valider_quantite(quantite)
    if erreur:
        return None, None, None, erreur
    return association.strip(), produit.strip().lower(), quantite, None


def reinitialiser():
    with _verrou():
        with open(INITIAL_FILE, "r", encoding="utf-8") as fichier:
            stocks = json.load(fichier)
        _ecrire_stocks(stocks)
        HISTORY_FILE.unlink(missing_ok=True)


def traiter_demande(association, produit, quantite, trace=None, delai=0):
    association, produit, quantite, erreur = valider_demande(
        association, produit, quantite
    )
    if erreur:
        return erreur

    with _verrou():
        if trace is not None:
            trace["lock"] = time.perf_counter()

        stocks = _lire_stocks()

        if delai:
            time.sleep(delai)

        if produit not in stocks:
            message = "Refus : produit inexistant"
            _historiser(association, produit, quantite, "refusee", message)
            return message

        if stocks[produit] >= quantite:
            stocks[produit] -= quantite
            _ecrire_stocks(stocks)
            message = (
                f"Demande acceptee pour {association}. "
                f"{quantite} de {produit} distribues."
            )
            _historiser(association, produit, quantite, "acceptee", message)
            return message

        message = f"Demande refusee pour {association}. Stock insuffisant."
        _historiser(association, produit, quantite, "refusee", message)
        return message
