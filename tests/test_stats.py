from utils.stats import calculer_statistiques


def test_statistiques_paralleles():
    stats = calculer_statistiques({"riz": 50, "pates": 40, "huile": 20})
    assert stats == {
        "total": 110,
        "nombre_produits": 3,
        "produit_max": "riz",
        "quantite_max": 50,
    }


def test_statistiques_stock_vide():
    stats = calculer_statistiques({})
    assert stats["total"] == 0
    assert stats["nombre_produits"] == 0
    assert stats["produit_max"] is None
