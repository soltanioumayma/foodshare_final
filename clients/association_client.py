import json
import socket

HOST = "127.0.0.1"
PORT = 5000


def envoyer_requete(payload):
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        client.settimeout(10)
        client.connect((HOST, PORT))

        message = json.dumps(payload, ensure_ascii=False) + "\n"
        client.sendall(message.encode("utf-8"))

        with client.makefile("r", encoding="utf-8") as fichier:
            ligne = fichier.readline()

        if not ligne:
            return {"erreur": "aucune reponse du serveur"}

        return json.loads(ligne)

    except (ConnectionError, OSError, TimeoutError) as erreur:
        return {"erreur": f"communication impossible : {erreur}"}

    finally:
        client.close()


def envoyer_demande(association, produit, quantite):
    reponse = envoyer_requete({
        "action": "demande",
        "association": association,
        "produit": produit,
        "quantite": quantite,
    })

    if "resultat" in reponse:
        texte = reponse["resultat"]
        print("\nRéponse du serveur :")
    else:
        texte = f"Erreur : {reponse.get('erreur')}"

    print(texte)
    return texte


def afficher_stock():
    reponse = envoyer_requete({"action": "stock"})
    if "stock" not in reponse:
        print("Erreur :", reponse.get("erreur"))
        return
    print("\n=== STOCK DISPONIBLE ===")
    for produit, quantite in sorted(reponse["stock"].items()):
        print(f"{produit:<25} {quantite}")


def afficher_statistiques():
    reponse = envoyer_requete({"action": "statistiques"})
    if "statistiques" not in reponse:
        print("Erreur :", reponse.get("erreur"))
        return
    s = reponse["statistiques"]
    print("\n=== STATISTIQUES FOODSHARE ===")
    print("Quantite totale :", s["total"])
    print("Nombre de produits :", s["nombre_produits"])
    print("Produit le plus disponible :", s["produit_max"], f"({s['quantite_max']})")


if __name__ == "__main__":

    print("===== FOODSHARE CLIENT =====")
    print("1. Faire une demande")
    print("2. Voir le stock")
    print("3. Voir les statistiques")

    choix = input("Votre choix : ").strip()

    if choix == "1":
        association = input("Nom de l'association : ")
        produit = input("Produit demandé : ")
        try:
            quantite = int(input("Quantité demandée : "))
        except ValueError:
            print("Erreur : la quantité doit être un nombre entier.")
        else:
            envoyer_demande(association, produit, quantite)
    elif choix == "2":
        afficher_stock()
    elif choix == "3":
        afficher_statistiques()
    else:
        print("Choix invalide.")
