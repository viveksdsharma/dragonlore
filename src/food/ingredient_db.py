import pandas as pd
from pathlib import Path


def load_ingredient_db(path=None):

    if path is None:
        path = (
            Path(__file__).resolve().parents[2]
            / "data"
            / "food"
            / "ingredient_master.xlsx"
        )

    return pd.read_excel(path)


def get_known_terms(db):

    names = set(
        db["Ingredient"]
        .astype(str)
        .str.lower()
        .str.strip()
    )

    return list(names)