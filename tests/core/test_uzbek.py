"""Özbek alifbosi yordamçilari."""

import pytest

from app.core.uzbek import normalize_uz, to_new_alphabet


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("O'quvchilarga savol bering", "Öquvçilarga savol bering"),
        ("Bog‘liq, g`oya, toʻgʻri", "Boğliq, ğoya, töğri"),
        ("Shunday ishlash kerak", "Şunday işlaş kerak"),
        ("CHIQISH", "ÇIQIŞ"),
        ("Prompt nima uchun kerak?", "Prompt nima uçun kerak?"),
    ],
)
def test_converts_old_spelling(old: str, new: str) -> None:
    assert to_new_alphabet(old) == new


@pytest.mark.parametrize(
    "text",
    [
        "few-shot va chain-of-thought usullari",
        "ChatGPT va LangChain",
        "`shell` buyruği",
        "Zero-shot prompting",
        "Prompt Engineeringdan savol",
    ],
)
def test_keeps_english_terms(text: str) -> None:
    assert to_new_alphabet(text) == text


def test_new_alphabet_text_is_unchanged() -> None:
    text = "Öquvçi javobini tuşuntirib bering."
    assert to_new_alphabet(text) == text


def test_normalize_makes_spellings_equal() -> None:
    assert normalize_uz("  Ali   Shermatov ") == normalize_uz("ali şermatov") == "ali şermatov"
    assert normalize_uz("O'tkir") == normalize_uz("ötkir")
