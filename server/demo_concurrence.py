
import threading
import time

from server import stock_manager


def _sans_verrou(stocks, association, produit, quantite, delai, trace):
    trace["lock"] = time.perf_counter()

    association, produit, quantite, erreur = stock_manager.valider_demande(
        association, produit, quantite
    )
    if erreur:
        return erreur
    if produit not in stocks:
        return "Refus : produit inexistant"

    if stocks[produit] >= quantite:
        if delai:
            time.sleep(delai)
        stocks[produit] -= quantite
        return (
            f"Demande acceptee pour {association}. "
            f"{quantite} de {produit} distribues."
        )

    return f"Demande refusee pour {association}. Stock insuffisant."


def _statut(message):
    if message.startswith("Demande acceptee"):
        return "acceptee"
    if message.startswith("Demande refusee"):
        return "refusee"
    return "invalide"


def executer_simulation(requetes, delai_ms=80, protege=True, reinitialiser=True):
    if reinitialiser:
        stock_manager.reinitialiser()

    avant = stock_manager.consulter_stocks()
    copie = dict(avant)
    delai = max(0.0, delai_ms) / 1000

    nombre = len(requetes)
    barriere = threading.Barrier(nombre)
    lignes = [None] * nombre

    def tache(i, demande):
        trace = {}
        barriere.wait()
        trace["debut"] = time.perf_counter()
        trace["thread"] = threading.current_thread().name
        trace["thread_id"] = threading.get_ident()

        args = (demande.get("association"), demande.get("produit"), demande.get("quantite"))
        if protege:
            message = stock_manager.traiter_demande(*args, trace=trace, delai=delai)
        else:
            message = _sans_verrou(copie, *args, delai, trace)

        trace["fin"] = time.perf_counter()
        lignes[i] = (demande, trace, message)

    threads = [
        threading.Thread(target=tache, args=(i, d), name=f"Thread-{i + 1}")
        for i, d in enumerate(requetes)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    apres = stock_manager.consulter_stocks() if protege else copie

    origine = min(trace["debut"] for _, trace, _ in lignes)
    ms = lambda instant: round((instant - origine) * 1000, 2)

    resultats = []
    for demande, trace, message in lignes:
        debut = ms(trace["debut"])
        fin = ms(trace["fin"])
        verrou = ms(trace.get("lock", trace["debut"]))
        resultats.append({
            "thread": trace["thread"],
            "thread_id": trace["thread_id"],
            "association": demande.get("association"),
            "produit": demande.get("produit"),
            "quantite": demande.get("quantite"),
            "debut_ms": debut,
            "verrou_ms": verrou,
            "fin_ms": fin,
            "attente_ms": round(verrou - debut, 2),
            "traitement_ms": round(fin - verrou, 2),
            "statut": _statut(message),
            "message": message,
            "ordre": None,
        })

    for rang, ligne in enumerate(sorted(
        (r for r in resultats if r["statut"] != "invalide" or r["attente_ms"] > 0
         or r["verrou_ms"] > r["debut_ms"]),
        key=lambda r: (r["verrou_ms"], r["debut_ms"]),
    ), start=1):
        ligne["ordre"] = rang

    produits, anomalies = [], []
    for nom in sorted({
        str(r["produit"]).strip().lower() for r in resultats
        if isinstance(r["produit"], str) and r["produit"].strip().lower() in avant
    }):
        distribue = sum(
            r["quantite"] for r in resultats
            if r["statut"] == "acceptee" and str(r["produit"]).strip().lower() == nom
        )
        coherent = apres[nom] >= 0 and apres[nom] == avant[nom] - distribue
        produits.append({
            "produit": nom, "avant": avant[nom], "apres": apres[nom],
            "distribue": distribue, "coherent": coherent,
        })
        if apres[nom] < 0:
            anomalies.append(
                f"Stock negatif pour {nom} : {apres[nom]} "
                f"({distribue} distribues alors qu'il n'y en avait que {avant[nom]})"
            )
        elif apres[nom] != avant[nom] - distribue:
            anomalies.append(f"Mise a jour perdue pour {nom}")

    return {
        "mode": "protege" if protege else "sans_verrou",
        "delai_ms": delai_ms,
        "threads": nombre,
        "duree_totale_ms": max(r["fin_ms"] for r in resultats),
        "requetes": resultats,
        "resume": {
            "acceptees": sum(r["statut"] == "acceptee" for r in resultats),
            "refusees": sum(r["statut"] == "refusee" for r in resultats),
            "invalides": sum(r["statut"] == "invalide" for r in resultats),
        },
        "produits": produits,
        "coherent": not anomalies,
        "anomalies": anomalies,
    }
