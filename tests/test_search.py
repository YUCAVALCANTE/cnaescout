import pytest

from cnaescout import search
from cnaescout._search import tokenize


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("restaurante", "5611-2/01"),
        ("lavanderia", "9601-7/01"),
        ("transporte escolar", "4924-8/00"),
        ("agência de viagens", "7911-2/00"),
    ],
)
def test_clear_descriptions_rank_first(text, code):
    result = search(text)
    assert result["status"] == "candidates"
    assert result["candidates"][0]["code"] == code
    assert result["candidates"][0]["matched_terms"]


def test_accents_case_plural_and_order_do_not_matter():
    first = [item["code"] for item in search("agências de viagens")["candidates"]]
    second = [item["code"] for item in search("VIAGEM AGENCIA")["candidates"]]
    assert first == second


def test_unknown_words_are_reported_not_hidden():
    result = search("zzxqw")
    assert result["status"] == "no_match"
    assert result["unknown_terms"] == ["zzxqw"]
    assert result["candidates"] == []
    partial = search("lavanderia zzxqw")
    assert partial["unknown_terms"] == ["zzxqw"]
    assert partial["candidates"][0]["score"] < search("lavanderia")["candidates"][0]["score"]


def test_only_function_words_gives_no_match():
    assert search("de para com")["status"] == "no_match"


def test_official_exclusions_are_shown():
    result = search("locação de automóveis com motorista", top_k=50)
    found = {item["code"]: item for item in result["candidates"]}
    assert any("4923-0/02" in line for line in found["4929-9/02"]["exclusions"])


def test_ranking_is_ordered_bounded_and_deterministic():
    result = search("comércio de peças", top_k=7)
    scores = [item["score"] for item in result["candidates"]]
    assert len(scores) == 7
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= score <= 1 for score in scores)
    assert result == search("comércio de peças", top_k=7)


@pytest.mark.parametrize("bad", ["", "   ", None, 5])
def test_empty_or_non_text_is_rejected(bad):
    with pytest.raises(ValueError):
        search(bad)


@pytest.mark.parametrize(
    "options", [{"top_k": 0}, {"top_k": True}, {"min_score": -0.1}, {"min_score": float("nan")}]
)
def test_invalid_options_are_rejected(options):
    with pytest.raises(ValueError):
        search("hotel", **options)


def test_tokenize():
    assert tokenize("Fabricação de Pães, e LANCHES!") == tokenize("fabricacoes pao lanche")
