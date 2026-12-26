# Decisions

## 2026-12-26: v0.1.0

- The commercial name CNAEScout replaces the planned Taxon (`taxon-cnae`).
- The output is a ranked list of suggestions. The package never confirms a classification: the
  legal choice of a CNAE code depends on facts that a short description does not contain.
- The catalogue is bundled so that the package works offline and results are reproducible. The
  IBGE payload does not declare its edition. It was identified as 2.3 because it has the 1,332
  subclasses that IBGE states for that edition. The SHA-256 of the original file is recorded.
- No explicit license was found for the CNAE endpoint. The texts are credited to IBGE/Concla in
  NOTICE and are not relicensed.
- Score = half TF-IDF cosine with the best official phrase, half share of query words covered by
  the subclass text. The coverage half was added because plain TF-IDF lost to simple word counting
  at top-1 on tuning phrases. It is not a probability.
- No synonym table in this version. Colloquial words that the official text does not use are
  listed in `unknown_terms` or rank poorly; see the evaluation.
- Runtime dependencies: none.
