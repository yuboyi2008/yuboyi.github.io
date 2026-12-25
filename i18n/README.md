Keep all 19 locale files in sync with en.json. Preserve 31 Degree Technology, 31°, model numbers and URLs. Rebuild the static English catalog and structured data after editing the English source.

## Stage 2

The shared Chinese-to-English source is .github/market.json. Each locale may add incremental specTerms overrides keyed by the exact Chinese term. Chinese uses source text. Other languages use local overrides, then the shared English value, then the original. Do not infer values. Preserve brands, model codes and numeric content. Existing English and Chinese need no duplicate overrides. The catalog synchronizer writes qa/missing-specs-report.json as a separate QA artifact. After a successful sync, run python tests/catalog_locales.py before approving the candidate. The report is not a public product asset.
