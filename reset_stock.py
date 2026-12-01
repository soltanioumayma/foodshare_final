
import shutil
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"

shutil.copyfile(DATA / "stocks_initial.json", DATA / "stocks.json")

for fichier in ("historique.jsonl", "stocks.json.lock", "stocks.json.tmp"):
    (DATA / fichier).unlink(missing_ok=True)

print("Stock reinitialise (riz = 50) et historique efface.")
