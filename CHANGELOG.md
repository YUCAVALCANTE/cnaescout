# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/); versões: [SemVer](https://semver.org/lang/pt-BR/).

## [0.1.0] - 2026-12-26

- Bundled CNAE-Subclasses 2.3 catalogue (1,332 subclasses) with source, date and SHA-256.
- Offline search by TF-IDF and term coverage, with the official phrase behind each suggestion.
- Unknown words and official exclusions are reported.
- Import of another edition saved from the IBGE API.
- CLI: `search`, `batch` (CSV to JSON) and `show`.
- Reproducible evaluation in `benchmarks/evaluate.py`.
