"""Tests for the recipe text parser and data layer."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import data
import parser


# ---------------------------------------------------------------------------
# normalize_fractions
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("inp,expected", [
    ("1/2 cup", "a half cup"),
    ("1 1/2 cups", "one and a half cups"),
    ("3/4 tsp", "three quarters tsp"),
    ("2 1/4 cups", "two and a quarter cups"),
])
def test_normalize_ascii_fractions(inp, expected):
    assert parser.normalize_fractions(inp) == expected


@pytest.mark.parametrize("inp,expected", [
    ("½ tsp", "a half tsp"),
    ("1¼ cups", "one and a quarter cups"),
    ("¾ cup", "three quarters cup"),
])
def test_normalize_unicode_fractions(inp, expected):
    assert parser.normalize_fractions(inp) == expected


def test_normalize_is_idempotent():
    once = parser.normalize_fractions("1 1/2 cups of 1/4 tsp salt")
    twice = parser.normalize_fractions(once)
    assert once == twice


def test_normalize_leaves_whole_numbers_alone():
    assert parser.normalize_fractions("bake for 2 hours") == "bake for 2 hours"


# ---------------------------------------------------------------------------
# parse_recipe_text
# ---------------------------------------------------------------------------

SAMPLE = """Grandma's Pancakes
A quick breakfast favorite.

Ingredients:
1 1/2 cups flour
2 eggs
1 cup milk

Directions:
Mix wet and dry ingredients.
Cook on a griddle until golden.

Notes:
Serve with maple syrup.
"""


def test_parse_full_recipe():
    result = parser.parse_recipe_text(SAMPLE)
    assert result["name"] == "Grandma's Pancakes"
    assert "1 1/2 cups flour" in result["ingredients"]
    assert "Cook on a griddle" in result["directions"]
    assert result["notes"] == "Serve with maple syrup."


def test_parse_omits_missing_notes():
    result = parser.parse_recipe_text("Simple Cake\n\nIngredients:\nflour\n\nDirections:\nBake it.\n")
    assert "notes" not in result
    assert result["name"] == "Simple Cake"


def test_parse_section_order_independent():
    text = "Fancy Pie\n\nDirections:\nBake first.\n\nIngredients:\nPie crust.\n"
    result = parser.parse_recipe_text(text)
    assert result["ingredients"] == "Pie crust."
    assert result["directions"] == "Bake first."


def test_parse_headers_case_insensitive():
    text = "Lower Case\n\ningredients:\nflour\n\ndirections:\nbake\n"
    result = parser.parse_recipe_text(text)
    assert result["ingredients"] == "flour"
    assert result["directions"] == "bake"


def test_parse_empty_text():
    result = parser.parse_recipe_text("")
    assert result == {"name": "", "ingredients": "", "directions": ""}


# ---------------------------------------------------------------------------
# data layer (uses a temp recipe file)
# ---------------------------------------------------------------------------

@pytest.fixture
def recipe_file(tmp_path, monkeypatch):
    path = tmp_path / "recipes.json"
    monkeypatch.setattr(data, "RECIPE_FILE", path)
    return path


def test_save_and_load_roundtrip(recipe_file):
    data.save_recipe({"name": "Test", "ingredients": "1/2 cup sugar",
                      "directions": "Stir in 1 1/2 tsp vanilla.", "notes": ""})
    loaded = data.load_recipe()
    assert loaded["name"] == "Test"
    # fractions normalized on save
    assert loaded["ingredients"] == "a half cup sugar"
    assert loaded["directions"] == "Stir in one and a half tsp vanilla."


def test_load_missing_file_returns_empty(recipe_file):
    assert data.load_recipe() == {}


def test_import_recipe_parses_and_saves(recipe_file):
    saved = data.import_recipe(SAMPLE)
    assert saved["name"] == "Grandma's Pancakes"
    assert recipe_file.exists()
    assert json.loads(recipe_file.read_text())["name"] == "Grandma's Pancakes"