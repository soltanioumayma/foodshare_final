import json
import threading

import pytest

from server import stock_manager


@pytest.fixture(autouse=True)
def stock_temporaire(tmp_path, monkeypatch):
    fichier = tmp_path / "stocks.json"
    fichier.write_text(json.dumps({"riz": 50, "pates": 40}), encoding="utf-8")
    monkeypatch.setattr(stock_manager, "STOCK_FILE", fichier)
    monkeypatch.setattr(stock_manager, "HISTORY_FILE", tmp_path / "historique.jsonl")
    return fichier


def test_consulter_stocks():
    assert stock_manager.consulter_stocks() == {"riz": 50, "pates": 40}


def test_demande_valide_acceptee():
    resultat = stock_manager.traiter_demande("Association A", "riz", 20)
    assert resultat.startswith("Demande acceptee")
    assert stock_manager.consulter_stocks()["riz"] == 30


def test_stock_insuffisant_refuse():
    resultat = stock_manager.traiter_demande("Association A", "riz", 60)
    assert "refusee" in resultat
    assert stock_manager.consulter_stocks()["riz"] == 50


def test_produit_inexistant():
    assert stock_manager.traiter_demande("A", "caviar", 1) == "Refus : produit inexistant"


@pytest.mark.parametrize("quantite", [0, -5, "30", None, True, float("nan"), float("inf"), 2.5])
def test_quantites_invalides(quantite):
    resultat = stock_manager.traiter_demande("A", "riz", quantite)
    assert resultat.startswith("Refus")
    assert stock_manager.consulter_stocks()["riz"] == 50


@pytest.mark.parametrize("association", ["", "   ", None, 12])
def test_association_invalide(association):
    assert stock_manager.traiter_demande(association, "riz", 5).startswith("Refus")


def test_produit_insensible_a_la_casse():
    assert stock_manager.traiter_demande("A", "  RIZ ", 10).startswith("Demande acceptee")


def test_historique_enregistre():
    stock_manager.traiter_demande("Association A", "riz", 10)
    stock_manager.traiter_demande("Association B", "riz", 999)
    historique = stock_manager.consulter_historique()
    assert [h["statut"] for h in historique] == ["acceptee", "refusee"]


def test_demandes_simultanees_stock_jamais_negatif():
    resultats = []

    def demander(nom):
        resultats.append(stock_manager.traiter_demande(nom, "riz", 30))

    threads = [threading.Thread(target=demander, args=(f"Association {i}",)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    acceptees = [r for r in resultats if r.startswith("Demande acceptee")]
    assert len(acceptees) == 1
    assert stock_manager.consulter_stocks()["riz"] == 20


def test_beaucoup_de_threads_stock_exact():
    resultats = []

    def demander(i):
        resultats.append(stock_manager.traiter_demande(f"A{i}", "riz", 5))

    threads = [threading.Thread(target=demander, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sum(r.startswith("Demande acceptee") for r in resultats) == 10
    assert stock_manager.consulter_stocks()["riz"] == 0


def test_ecriture_atomique_pas_de_fichier_temporaire():
    stock_manager.traiter_demande("A", "riz", 1)
    assert not (stock_manager.STOCK_FILE.parent / "stocks.json.tmp").exists()
