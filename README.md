# FoodShare
### Système distribué de gestion et de redistribution des dons alimentaires

## 1. Présentation du projet

FoodShare est un système client-serveur qui gère un stock alimentaire centralisé et traite les demandes de plusieurs associations **en parallèle**, sans jamais distribuer plus que le stock disponible.

Le projet met en pratique :
- les **sockets TCP** (communication client / serveur),
- le **threading** (traitement simultané des demandes, protégé par un verrou),
- le **multiprocessing** (calcul parallèle des statistiques),
- une **console web** pour tester et visualiser tout cela.

## 2. Objectifs

- Gérer un stock alimentaire centralisé.
- Traiter plusieurs demandes simultanées sans incohérence (stock jamais négatif).
- Calculer des statistiques en parallèle avec plusieurs processus.
- Visualiser le fonctionnement des threads et démontrer l'utilité du verrou.

## 3. Architecture

```text
 Association A ─┐
 Association B ─┼─ TCP / Socket ─► Serveur FoodShare ─► File d'attente ─► Workers (threads)
 Association C ─┘                                                              │
                                                                    Verrou (Lock thread + fichier)
 Console web ─► API Flask ───────────────────────────────────────────────────►│
                                                                         stocks.json
```

Le serveur TCP et l'API Flask utilisent **la même logique** (`server/stock_manager.py`) : un `threading.Lock` protège les threads d'un même processus, et un verrou de fichier protège le stock entre processus différents. L'écriture de `stocks.json` est atomique (fichier temporaire puis `os.replace`).

## 4. Console web (interface de démonstration)

```bash
pip install -r requirements.txt
python api/http_server.py
```

Puis ouvrir **http://127.0.0.1:8000**.

| Fonction | Ce qu'elle montre |
|---|---|
| Scénarios prêts à l'emploi | Course au riz, rafale de 20 threads, multi-produits, stock épuisé, requêtes invalides, scénario personnalisé |
| Diagramme d'exécution des threads (Gantt) | Chaque thread : attente du verrou (hachuré) puis traitement (vert = acceptée, rouge = refusée) |
| Mode « Sans verrou » | La **race condition** : plusieurs threads lisent le même stock, le stock devient négatif |
| Bouton « Comparer avec / sans verrou » | Même scénario exécuté dans les deux modes, côte à côte |
| Durée de traitement simulée | Rend la file d'attente des threads visible |
| Statistiques parallèles | 3 processus (PID, temps de démarrage, temps de calcul) + Queue + top 10 |
| Stock en direct, historique | Variations de stock après chaque simulation |

## 5. Organisation du projet

```text
FoodShare/
├── server/
│   ├── main_server.py        # serveur TCP + workers
│   ├── request_handler.py    # réception, file d'attente, workers
│   ├── stock_manager.py      # stock protégé, validation, historique
│   └── demo_concurrence.py   # simulation de threads pour la console web
├── clients/
│   └── association_client.py # client TCP (menu)
├── api/
│   └── http_server.py        # API Flask + service de la console web
├── web/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── utils/
│   └── stats.py              # statistiques en multiprocessing
├── data/
│   ├── stocks.json
│   └── stocks_initial.json   # état de référence
├── tests/                    # tests pytest avec assertions
├── demo_concurrent_tcp.py    # demande simultanées via TCP
├── reset_stock.py
└── requirements.txt
```

## 6. Fonctionnement

### Gestion des demandes
Une association envoie son nom, un produit et une quantité **entière**. Le serveur refuse toute demande invalide (quantité ≤ 0, non numérique, décimale, produit inexistant, nom vide) et n'accepte que si le stock est suffisant. Chaque demande est enregistrée dans `data/historique.jsonl`.

### Traitement concurrent
Les demandes passent par une `Queue` consommée par 3 workers. La section critique (lecture, vérification, écriture du stock) est protégée par un verrou : une seule thread à la fois la traverse.

### Calcul parallèle des statistiques

```mermaid
flowchart TD
    A["Processus principal<br/>charge stocks.json"] --> P1["Processus 1<br/>calcule le total"]
    A --> P2["Processus 2<br/>compte les produits"]
    A --> P3["Processus 3<br/>trouve le maximum"]
    P1 --> Q["Queue<br/>récupère les résultats"]
    P2 --> Q
    P3 --> Q
    Q --> F["Processus principal<br/>affiche les statistiques"]
```

Les résultats sont lus dans la `Queue` **avant** les `join()` pour éviter tout blocage.

## 7. Installation et exécution

```bash
pip install -r requirements.txt
python reset_stock.py                    # remet le stock initial

python api/http_server.py                # console web  → http://127.0.0.1:8000

python -m server.main_server             # serveur TCP (terminal 1)
python -m clients.association_client     # client (terminal 2)
python demo_concurrent_tcp.py            # demandes simultanées via TCP
python -m utils.stats                    # statistiques parallèles
```

## 8. Tests

```bash
pytest
```

34 tests vérifient : acceptation / refus, validation des entrées, historique, écriture atomique, **3 demandes simultanées de 30 riz pour un stock de 50 → une seule acceptée (stock final 20)**, 20 threads simultanés, sérialisation des sections critiques, détection de la race condition sans verrou, statistiques multiprocessing, et l'API / la console web.

## 9. Limites et améliorations possibles

- Base de données à la place du fichier JSON.
- Authentification des associations.
- Communication entre plusieurs ordinateurs.
- Notifications lorsqu'un produit devient presque épuisé.

## 10. Conclusion

FoodShare illustre la programmation distribuée et parallèle en Python : sockets, threads synchronisés par un verrou, processus parallèles et file de communication. La console web permet de **voir** ces mécanismes fonctionner et de comprendre pourquoi la synchronisation est indispensable.
