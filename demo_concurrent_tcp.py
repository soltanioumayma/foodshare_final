
import threading

from clients.association_client import envoyer_demande

associations = [
    ("Association A", "riz", 30),
    ("Association B", "riz", 30),
    ("Association C", "riz", 30),
]

resultats = []


def lancer_association(nom, produit, quantite):
    resultats.append(envoyer_demande(nom, produit, quantite))


print("=== TEST DES DEMANDES SIMULTANEES ===")

threads = [threading.Thread(target=lancer_association, args=a) for a in associations]
for t in threads:
    t.start()
for t in threads:
    t.join()

acceptees = sum(r.startswith("Demande acceptee") for r in resultats)
refusees = len(resultats) - acceptees

print(f"\nAcceptees : {acceptees} | Refusees : {refusees}")
assert acceptees == 1, "Une seule demande de 30 riz doit etre acceptee (stock = 50)"
print("OK : le stock n'a jamais ete depasse.")
