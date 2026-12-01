import json

import pytest

from server import stock_manager
from server.demo_concurrence import executer_simulation


@pytest.fixture(autouse=True)
def fichiers_temporaires(tmp_path, monkeypatch):
    initial = tmp_path / "stocks_initial.json"
    initial.write_text(json.dumps({"riz": 50, "pates": 40}), encoding="utf-8")
    monkeypatch.setattr(stock_manager, "STOCK_FILE", tmp_path / "stocks.json")
    monkeypatch.setattr(stock_manager, "INITIAL_FILE", initial)
    monkeypatch.setattr(stock_manager, "HISTORY_FILE", tmp_path / "historique.jsonl")
    stock_manager.reinitialiser()


COURSE = [{"association": f"A{i}", "produit": "riz", "quantite": 30} for i in range(3)]


def test_simulation_protegee_coherente():
    res = executer_simulation(COURSE, delai_ms=40, protege=True)
    assert res["resume"]["acceptees"] == 1
    assert res["resume"]["refusees"] == 2
    assert res["coherent"] is True
    assert res["produits"][0]["apres"] == 20


def test_threads_serialisees_par_le_verrou():
    res = executer_simulation(COURSE, delai_ms=40, protege=True)
    passages = sorted((r["verrou_ms"], r["fin_ms"]) for r in res["requetes"])
    for (_, fin), (debut_suivant, _) in zip(passages, passages[1:]):
        assert debut_suivant >= fin - 1  # tolerance d'1 ms
    assert sorted(r["ordre"] for r in res["requetes"]) == [1, 2, 3]


def test_simulation_sans_verrou_detecte_la_race_condition():
    res = executer_simulation(COURSE, delai_ms=60, protege=False)
    assert res["resume"]["acceptees"] == 3          # sur-distribution
    assert res["coherent"] is False
    assert res["produits"][0]["apres"] < 0
    # Le vrai stock n'a pas ete modifie par la simulation en memoire
    assert stock_manager.consulter_stocks()["riz"] == 50


def test_requetes_invalides_classees():
    requetes = [
        {"association": "A", "produit": "riz", "quantite": -1},
        {"association": "", "produit": "riz", "quantite": 5},
        {"association": "B", "produit": "riz", "quantite": 5},
    ]
    res = executer_simulation(requetes, delai_ms=0, protege=True)
    assert res["resume"] == {"acceptees": 1, "refusees": 0, "invalides": 2}


def test_reinitialiser_remet_le_stock():
    stock_manager.traiter_demande("A", "riz", 30)
    stock_manager.reinitialiser()
    assert stock_manager.consulter_stocks()["riz"] == 50
    assert stock_manager.consulter_historique() == []
