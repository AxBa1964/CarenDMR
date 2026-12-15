"""Box-Kurzanleitung (PDF) passt zur Tastenbelegung im Code (0.2.1.374)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from carendmr.box.keypad.controller import DIGIT_KEYS, KeypadController

ROOT = Path(__file__).resolve().parent.parent


def _generator():
    spec = importlib.util.spec_from_file_location(
        "make_box_kurzanleitung", ROOT / "packaging" / "make_box_kurzanleitung.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _AnyActions:
    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def test_anleitung_erklaert_jede_taste_und_geste():
    dispatch = KeypadController(_AnyActions())._build_dispatch()
    assert set(dispatch) == _generator().COVERED


def test_zifferntabelle_hat_alle_ziffern():
    labels = _generator().KEY_LABELS
    assert set(DIGIT_KEYS) <= set(labels)
    assert sorted(DIGIT_KEYS.values()) == list("0123456789")


def test_tastenbild_zeigt_alle_zwoelf_tasten():
    plate = _generator().PLATE
    assert len(plate) == 12
    assert {name for name, *_ in plate} == set(_generator().KEY_LABELS)


def test_pdf_liegt_im_repo():
    assert (ROOT / "docs" / "box" / "CarenDMR-Box_Kurzanleitung.pdf").is_file()
