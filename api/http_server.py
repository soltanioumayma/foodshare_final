
import os
import sys
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from server import stock_manager
from server.demo_concurrence import executer_simulation
from server.stock_manager import consulter_historique, consulter_stocks, traiter_demande
from utils.stats import calculer_statistiques_detaillees

WEB_DIR = BASE_DIR / "web"

app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="")
CORS(app)

_simulation_lock = threading.Lock()

MAX_THREADS = 40
MAX_DELAI_MS = 300


@app.get("/")
def accueil():
    return send_from_directory(WEB_DIR, "index.html")


@app.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "service": "FoodShare API",
        "pid": os.getpid(),
        "threads_actifs": threading.active_count(),
    })


@app.get("/api/stock")
def get_stock():
    try:
        stocks = consulter_stocks()
        items = [{"name": name, "quantity": qty} for name, qty in stocks.items()]
        items.sort(key=lambda x: x["name"])
        return jsonify({
            "stock": items,
            "total": sum(stocks.values()),
            "count": len(stocks),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.post("/api/request")
def submit_request():
    data = request.get_json(silent=True) or {}

    association = (data.get("association") or "").strip()
    produit = (data.get("produit") or "").strip()
    quantite = data.get("quantite")

    if not association:
        return jsonify({"success": False, "message": "Le nom de l'association est obligatoire."}), 400
    if not produit:
        return jsonify({"success": False, "message": "Le produit est obligatoire."}), 400
    try:
        quantite = float(quantite)
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "La quantite doit etre un nombre."}), 400
    if quantite <= 0:
        return jsonify({"success": False, "message": "La quantite doit etre superieure a zero."}), 400

    try:
        resultat = traiter_demande(association, produit, quantite)
        accepted = resultat.lower().startswith("demande acceptee")
        return jsonify({
            "success": accepted,
            "message": resultat,
            "association": association,
            "produit": produit,
            "quantite": quantite,
        })
    except Exception as e:
        return jsonify({"success": False, "message": f"Erreur serveur : {e}"}), 500


@app.post("/api/simulate")
def simulate():
    data = request.get_json(silent=True) or {}
    requetes = data.get("requetes")

    if not isinstance(requetes, list) or not 1 <= len(requetes) <= MAX_THREADS:
        return jsonify({"error": f"Fournir entre 1 et {MAX_THREADS} requetes."}), 400
    if not all(isinstance(r, dict) for r in requetes):
        return jsonify({"error": "Chaque requete doit etre un objet JSON."}), 400

    try:
        delai_ms = float(data.get("delai_ms", 80))
    except (TypeError, ValueError):
        return jsonify({"error": "delai_ms doit etre un nombre."}), 400
    delai_ms = min(max(delai_ms, 0), MAX_DELAI_MS)

    protege = bool(data.get("protege", True))
    reinitialiser = bool(data.get("reinitialiser", True))

    with _simulation_lock:
        try:
            return jsonify(executer_simulation(requetes, delai_ms, protege, reinitialiser))
        except Exception as e:
            return jsonify({"error": f"Erreur de simulation : {e}"}), 500


@app.post("/api/reset")
def reset():
    with _simulation_lock:
        stock_manager.reinitialiser()
    return jsonify({"success": True, "message": "Stock reinitialise."})


@app.get("/api/history")
def history():
    try:
        limite = request.args.get("limit", default=50, type=int)
        return jsonify({"history": consulter_historique(limite)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.get("/api/statistics")
def statistics():
    try:
        stocks = consulter_stocks()

        debut = time.perf_counter()
        stats, processus = calculer_statistiques_detaillees(stocks)
        duree_ms = round((time.perf_counter() - debut) * 1000, 1)

        top = sorted(
            [{"name": k, "quantity": v} for k, v in stocks.items()],
            key=lambda x: x["quantity"],
            reverse=True,
        )[:10]

        return jsonify({
            "total": stats["total"],
            "count": stats["nombre_produits"],
            "max_product": stats["produit_max"],
            "max_quantity": stats["quantite_max"],
            "products": top,
            "processus": processus,
            "duree_ms": duree_ms,
            "pid_principal": os.getpid(),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("=" * 52)
    print("  FoodShare - console web : http://127.0.0.1:8000")
    print("=" * 52)
    app.run(host="127.0.0.1", port=8000, debug=False, threaded=True)
