# CNAEScout

Suggests CNAE subclasses for Brazilian business activity descriptions, offline, showing the official text behind each suggestion.
Part of the [Open Data Engineering Toolkit](https://github.com/YUCAVALCANTE/open-data-engineering-toolkit).

[![CI](https://github.com/YUCAVALCANTE/cnaescout/actions/workflows/ci.yml/badge.svg)](https://github.com/YUCAVALCANTE/cnaescout/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/cnaescout)](https://pypi.org/project/cnaescout/)

[Português](#português)

## Install

```bash
pip install cnaescout
```

Python 3.11+, no runtime dependencies, no network access.

## Quickstart

```python
from cnaescout import search

result = search("transporte escolar", top_k=3)
for item in result["candidates"]:
    print(item["code"], item["description"], item["score"], item["matched_text"])
```

```bash
cnaescout search "transporte escolar" --top-k 3
cnaescout batch companies.csv --id-column id --text-column description -o suggestions.json
cnaescout show 4924-8/00
```

Descriptions must be in Portuguese, the language of the taxonomy. `batch` reads a UTF-8, comma-separated CSV and keeps every row, including empty ones. Output files are never overwritten. Exit code 0 means the search ran, even without candidates; 2 means invalid input or an I/O error.

## What each result contains

| Field | Meaning |
| --- | --- |
| `code`, `description` | Official subclass |
| `score` | 0 to 1: half TF-IDF similarity with the best official phrase, half share of your words found in the subclass text. **Not a probability** |
| `matched_text`, `matched_terms` | The official phrase that matched best, and the word stems in common |
| `exclusions` | Official "does not include" notes close to your text, usually with the right code |
| `unknown_terms` | Word stems that appear nowhere in the taxonomy, so they could not help |

A result is a suggestion for a person to review, not a tax or legal classification.

## Data

The package includes the **CNAE-Subclasses 2.3** texts from IBGE/Concla: 1,332 subclasses and 17,282 activity phrases, retrieved on 2026-12-26 from the [IBGE API](https://servicodados.ibge.gov.br/api/v2/cnae/subclasses). Every report carries the edition, source and SHA-256. The texts belong to their official source and are not covered by this package's license; see [NOTICE](NOTICE).

To use another edition, save the API response and import it:

```python
from cnaescout import Index, load_catalog

index = Index(load_catalog("subclasses.json", edition="CNAE-Subclasses 2.4"))
```

## How good is it?

| Test (none of these examples guided the design) | Queries | Right code first | In the top 3 | In the top 5 |
| --- | ---: | ---: | ---: | ---: |
| Everyday descriptions, CNAEScout | 45 | **71.1%** | 84.4% | 86.7% |
| Everyday descriptions, baseline | 45 | 48.9% | 68.9% | 80.0% |
| Official phrases, CNAEScout | 821 | **59.7%** | 77.7% | 83.1% |
| Official phrases, baseline | 821 | 52.6% | 68.6% | 75.2% |

Measured on Windows with Python 3.13. Building the index took about 1 second and each search about 7 ms on that machine.

- **Everyday descriptions** are 45 short texts such as "borracharia", written and labelled by the author before the scoring was tuned; one label was later corrected against the official text. This is a small sample and no substitute for a test with your own data.
- **Official phrases** were removed from the index and used as queries. They share the vocabulary of the taxonomy, so they are easier than real text.
- The **baseline** ranks subclasses by the number of query words they contain.

The search matches words, not meaning. "Serviço de motoboy", for example, does not reach the right subclass (fast delivery) among the first ten. Reproduce with `python benchmarks/evaluate.py`.

## Português

O CNAEScout sugere subclasses CNAE a partir da descrição de uma atividade, sem internet, e mostra o texto oficial que sustenta cada sugestão.

```python
from cnaescout import search

search("transporte escolar")["candidates"][0]["code"]  # "4924-8/00"
```

- O pacote traz a CNAE-Subclasses 2.3 do IBGE/Concla, com fonte, data e SHA-256 em cada relatório.
- A nota vai de 0 a 1 e **não é uma probabilidade**.
- Palavras que não existem na tabela oficial aparecem em `unknown_terms`.
- `exclusions` mostra as notas oficiais de "não compreende" parecidas com o seu texto.
- O resultado é uma sugestão para revisão humana e não substitui o enquadramento fiscal ou legal.

## Development

```bash
pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy src
pytest
```

Decisions: [docs/decisions.md](docs/decisions.md). License: Apache-2.0 (code).
