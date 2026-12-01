import json

import pytest

pytest.importorskip("flask_cors")

from server import stock_manager


@pytest.fixture()
def client(tmp_path, monkeypatch):
    initial = tmp_path / "stocks_initial.json"
    initial.write_text(json.dumps({"riz": 50, "pates": 40, "huile": 20}), encoding="utf-8")
    monkeypatch.setattr(stock_manager, "STOCK_FILE", tmp_path / "stocks.json")
    monkeypatch.setattr(stock_manager, "INITIAL_FILE", initial)
    monkeypatch.setattr(stock_manager, "HISTORY_FILE", tmp_path / "historique.jsonl")
    stock_manager.reinitialiser()

    from api.http_server import app
    return app.test_client()


def test_page_accueil(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"FoodShare" in res.data


def test_fichiers_statiques(client):
    assert client.get("/app.js").status_code == 200
    assert client.get("/style.css").status_code == 200


def test_simulate_course_au_riz(client):
    requetes = [{"association": f"A{i}", "produit": "riz", "quantite": 30} for i in range(3)]
    res = client.post("/api/simulate", json={"requetes": requetes, "delai_ms": 20})
    data = res.get_json()
    assert res.status_code == 200
    assert data["resume"]["acceptees"] == 1
    assert data["coherent"] is True


def test_simulate_refuse_trop_de_threads(client):
    res = client.post("/api/simulate", json={"requetes": [{}] * 100})
    assert res.status_code == 400


def test_statistics_multiprocessing(client):
    data = client.get("/api/statistics").get_json()
    assert data["total"] == 110
    assert data["count"] == 3
    assert data["max_product"] == "riz"
    pids = {p["pid"] for p in data["processus"]}
    assert len(pids) == 3 and data["pid_principal"] not in pids


def test_reset_et_historique(client):
    client.post("/api/request", json={"association": "X", "produit": "riz", "quantite": 5})
    assert len(client.get("/api/history").get_json()["history"]) == 1
    client.post("/api/reset")
    assert client.get("/api/history").get_json()["history"] == []
