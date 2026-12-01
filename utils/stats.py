
import multiprocessing
import os
import queue as queue_module
import time


CONTEXTE = multiprocessing.get_context("spawn")


def calculer_total(stock):
    return sum(stock.values())


def compter_produits(stock):
    return len(stock)


def produit_max(stock):
    if not stock:
        return [None, 0]
    produit = max(stock, key=stock.get)
    return [produit, stock[produit]]


CALCULS = {
    "total": ("Calculer le total", calculer_total),
    "nombre": ("Compter les produits", compter_produits),
    "maximum": ("Trouver le maximum", produit_max),
}


def _executer(nom, stock, file_resultats, instant_lancement):
    debut = time.perf_counter()
    demarrage_ms = (time.time() - instant_lancement) * 1000
    valeur = CALCULS[nom][1](stock)
    file_resultats.put({
        "nom": nom,
        "libelle": CALCULS[nom][0],
        "valeur": valeur,
        "pid": os.getpid(),
        "demarrage_ms": round(demarrage_ms, 1),
        "duree_ms": round((time.perf_counter() - debut) * 1000, 3),
    })


def calculer_statistiques_detaillees(stock, timeout=15):
    file_resultats = CONTEXTE.Queue()
    instant = time.time()
    processus = [
        CONTEXTE.Process(target=_executer, args=(nom, stock, file_resultats, instant))
        for nom in CALCULS
    ]

    for p in processus:
        p.start()

    details = {}
    try:
        for _ in processus:
            resultat = file_resultats.get(timeout=timeout)
            details[resultat["nom"]] = resultat
    except queue_module.Empty:
        raise TimeoutError("Un processus de calcul n'a pas repondu.")
    finally:
        for p in processus:
            p.join(timeout=5)
            if p.is_alive():
                p.terminate()

    statistiques = {
        "total": details["total"]["valeur"],
        "nombre_produits": details["nombre"]["valeur"],
        "produit_max": details["maximum"]["valeur"][0],
        "quantite_max": details["maximum"]["valeur"][1],
    }
    return statistiques, [details[nom] for nom in CALCULS]


def calculer_statistiques(stock, timeout=15):
    return calculer_statistiques_detaillees(stock, timeout)[0]


if __name__ == "__main__":
    from server.stock_manager import consulter_stocks

    stats = calculer_statistiques(consulter_stocks())

    print("=== STATISTIQUES FOODSHARE ===")
    print("Quantite totale :", stats["total"])
    print("Nombre de produits :", stats["nombre_produits"])
    print("Produit le plus disponible :", stats["produit_max"])
    print("Quantite :", stats["quantite_max"])
