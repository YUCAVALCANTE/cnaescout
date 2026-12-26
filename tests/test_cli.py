import json

import pytest

from cnaescout._cli import main


def run(capfdbinary, *args):
    code = main(list(args))
    out, err = capfdbinary.readouterr()
    return code, json.loads(out.decode("utf-8")) if out else None, err.decode("utf-8", "replace")


def test_search_reports_edition(capfdbinary):
    code, payload, _ = run(capfdbinary, "search", "lavanderia", "--top-k", "1")
    assert code == 0
    assert payload["catalog"]["edition"] == "CNAE-Subclasses 2.3"
    assert [item["code"] for item in payload["result"]["candidates"]] == ["9601-7/01"]


def test_show(capfdbinary):
    code, payload, _ = run(capfdbinary, "show", "5611201")
    assert code == 0
    assert payload["subclass"]["code"] == "5611-2/01"
    code, payload, err = run(capfdbinary, "show", "9999999")
    assert (code, payload) == (2, None)
    assert "is not in" in err


def test_batch_keeps_every_row_and_never_overwrites(tmp_path, capfdbinary):
    source = tmp_path / "in.csv"
    source.write_text("id,description\n001,Lavanderia\n002,\n003,zzxqw\n", encoding="utf-8")
    before = source.read_bytes()
    output = tmp_path / "out.json"
    assert main(["batch", str(source), "-o", str(output)]) == 0
    results = json.loads(output.read_text(encoding="utf-8"))["results"]
    assert [(row["id"], row["status"]) for row in results] == [
        ("001", "candidates"),
        ("002", "empty_description"),
        ("003", "no_match"),
    ]
    assert source.read_bytes() == before
    saved = output.read_bytes()
    assert main(["batch", str(source), "-o", str(output)]) == 2
    assert output.read_bytes() == saved


@pytest.mark.parametrize(
    "content",
    [
        "id,text\n1,hotel\n",
        "id,description\n1,hotel\n1,bar\n",
        "id,description\n,hotel\n",
        "id,description\n1,hotel,x\n",
        "id,description\n1\n",
        "id,id,description\n1,1,hotel\n",
        "",
    ],
)
def test_malformed_batches_fail(tmp_path, capfdbinary, content):
    source = tmp_path / "in.csv"
    source.write_text(content, encoding="utf-8")
    code, payload, err = run(capfdbinary, "batch", str(source))
    assert (code, payload) == (2, None)
    assert err.startswith("cnaescout:")
