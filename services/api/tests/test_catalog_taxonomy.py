"""D66: the committed taxonomy and mapping CSVs are consistent, and known traps land right."""

import csv

import pytest

from app.catalog.classify import ANY_SCOPE, MAPPINGS, subcategory_for
from app.catalog.models import CATEGORIES
from app.catalog.taxonomy import BY_KEY, DEPARTMENTS, OTHER, SUBCATEGORIES


def _rows(name: str) -> list[dict[str, str]]:
    with (MAPPINGS / name).open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_every_subcategory_has_a_known_department_and_category():
    keys = [sub.key for sub in SUBCATEGORIES]
    assert len(keys) == len(set(keys))
    for sub in SUBCATEGORIES:
        assert sub.department in DEPARTMENTS
        assert sub.category in CATEGORIES
        assert not (sub.essential and sub.older)
    assert OTHER not in BY_KEY


def test_type_mappings_name_a_subcategory_a_department_or_ambiguous():
    rows = _rows("product_types.csv")
    assert rows
    seen = set()
    for row in rows:
        value = row["subcategory"]
        assert (
            value in BY_KEY
            or value == "ambiguous"
            or (value.startswith("dept:") and value[5:] in DEPARTMENTS)
        ), row
        key = (row["chain"], row["product_type"])
        assert key not in seen, row
        seen.add(key)


def test_head_word_mappings_name_a_subcategory_in_scope():
    rows = _rows("head_words.csv")
    assert rows
    seen = set()
    for row in rows:
        assert row["subcategory"] in BY_KEY, row
        assert row["scope"] == ANY_SCOPE or row["scope"] in DEPARTMENTS, row
        assert 1 <= len(row["words"].split()) <= 2, row
        key = (row["scope"], row["words"])
        assert key not in seen, row
        seen.add(key)


@pytest.mark.parametrize(
    ("chain", "product_type", "title", "expected"),
    [
        ("motsetsim", "", "מוצץ סיליקון 0-6 חודשים", {"pacifiers"}),
        ("motsetsim", "", "נשכן סיליקון בצורת פרי", {"teethers"}),
        ("shilav", "", "שידת החתלה 3 מגירות לבן", {"changing_dressers"}),
        ("baby-star", "", "סדין לעגלה כותנה", {"sheets"}),
        ("agalis", "", "מוניטור וידאו לתינוק", {"monitors"}),
        ("shilav", "", "גרב למוניטור נשימה", {"monitors"}),
        ("baby-star", "", "בוסטר אוכל הגבהה ורוד", {"high_chairs"}),
        ("baby-star", "", "בוסטר ישיבה טוויגי מיילס אפור", {"boosters"}),
        ("agalis", "", "עגלה משולבת קומפקטית", {"strollers"}),
        ("agalis", "", "טיולון קל משקל", {"light_strollers"}),
    ],
)
def test_known_traps_land_in_the_right_need(chain, product_type, title, expected):
    assert subcategory_for(chain, product_type, title) in expected
