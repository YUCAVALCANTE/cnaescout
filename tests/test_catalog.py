import json

import pytest

from cnaescout import load_catalog, normalize_code

ITEM = {
    "id": "0111301",
    "descricao": "CULTIVO DE ARROZ",
    "classe": {
        "id": "01113",
        "descricao": "CULTIVO DE CEREAIS",
        "grupo": {"id": "011", "divisao": {"id": "01", "secao": {"id": "A"}}},
    },
    "atividades": [" ARROZ; CULTIVO DE "],
    "observacoes": [
        "Esta subclasse compreende - o cultivo de arroz\r\n- a colheita",
        "Esta subclasse NÃO compreende - o beneficiamento de arroz (1061-9/01)",
    ],
}


def test_bundled_edition_is_complete():
    catalog = load_catalog()
    assert catalog.edition == "CNAE-Subclasses 2.3"
    assert len(catalog.subclasses) == 1332
    assert len({item.class_code for item in catalog.subclasses}) == 671
    assert len({item.division for item in catalog.subclasses}) == 87
    assert len(catalog.source_sha256) == 64
    assert sum(len(item.activities) for item in catalog.subclasses) == 17282


def test_lookup_accepts_both_layouts():
    catalog = load_catalog()
    assert catalog.get("5611-2/01") is catalog.get("5611201")
    assert catalog.get("0111301").formatted == "0111-3/01"
    with pytest.raises(KeyError):
        catalog.get("9999999")


@pytest.mark.parametrize("code", ["111301", "", "56112011", "5611.201", "٥٦١١٢٠١"])
def test_invalid_codes_are_rejected(code):
    with pytest.raises(ValueError):
        normalize_code(code)


def test_numbers_are_rejected_because_zeros_were_lost():
    with pytest.raises(ValueError, match="leading zeros"):
        normalize_code(111301)


def test_import_ibge_file(tmp_path):
    path = tmp_path / "edition.json"
    path.write_text(json.dumps([ITEM], ensure_ascii=False), encoding="utf-8")
    before = path.read_bytes()
    catalog = load_catalog(path, edition="test")
    subclass = catalog.get("0111301")
    assert subclass.activities == ("ARROZ; CULTIVO DE",)
    assert subclass.includes == ("o cultivo de arroz", "a colheita")
    assert subclass.excludes == ("o beneficiamento de arroz (1061-9/01)",)
    assert catalog.provenance()["edition"] == "test"
    assert path.read_bytes() == before


def test_import_requires_edition_and_valid_content(tmp_path):
    path = tmp_path / "edition.json"
    path.write_text(json.dumps([ITEM, ITEM]), encoding="utf-8")
    with pytest.raises(ValueError, match="requires its edition"):
        load_catalog(path)
    with pytest.raises(ValueError, match="duplicate"):
        load_catalog(path, edition="x")
    path.write_text('[{"id": "0111301"}]', encoding="utf-8")
    with pytest.raises(ValueError, match="layout"):
        load_catalog(path, edition="x")
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="nonempty"):
        load_catalog(path, edition="x")
    with pytest.raises(ValueError, match="imported"):
        load_catalog(edition="x")
