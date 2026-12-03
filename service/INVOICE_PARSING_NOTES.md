# Invoice-only attribute correction

The first stage previously reused enrichment heuristics. That lost SIL in
SIL/14K and SIL/18K, defaulted unspecified gold color to Yellow, interpreted
substrate materials as gemstones, and used the supplier group as watch brand.

`invoice_attributes.py` now corrects the affected fields from the purchased-line
description. Other normalized baseline attributes are retained. The existing
request/response models and BC integration remain unchanged.

- SIL, S/S, sterling and silver map to STSILVER. SIL/14K and SIL/18K preserve
  both components. No yellow color is inferred from fineness alone.
- 14KW/14KTW and explicit White Gold map to White. Y/R suffixes and explicit
  Yellow/Rose/Pink Gold are handled without defaulting unspecified colors.
- Whole-word stone matches prevent Zirconium from matching Zircon. Tantalum,
  Titanium and Forged Carbon are not treated as gemstones. DI in a purchased
  line is interpreted as Diamond. Generic vendor footers are not supplied to
  these rules.
- An unset mounting does not acquire a present stone or its shape from its
  advertised setting capacity.
- The item brand takes precedence over supplier group for watches. AUTO is
  recognized as Automatic; millimetres alone do not select the watch branch.
- Missing references/descriptions, model-reported uncertain references,
  unmapped materials and empty results set the existing needs_review and
  review_reason fields. No new public fields are added.

The prompt asks for literal reference reading and explicit review of illegible
characters. This is not an OCR correctness guarantee. No table of actual SKU
substitutions is applied: 0/O, 5/S, 6/8 errors must still be checked against
the original image. Unknown materials remain empty rather than mapped to a
different material. Review flags may block the batch runner until checked.

Validation: 42 offline unit/workflow/handler/contract tests and Python syntax
checks. Saved line descriptions were replayed for the observed mixed-metal,
Stuller, Lashbrook and Longines cases. No new model calls, Firecrawl usage,
BC writes or server deployments were performed during development.

Deploy to test port 8001 first. Re-run the affected invoices and compare
references with the scans before using prefill as locked search constraints.
The batch's four blocked SKU cases still require a visual check. Keep the
original parser archive for an unchanged end-to-end quality baseline; mark
any manually corrected test inputs separately when measuring Firecrawl cost.

Pending separately: per-item Firecrawl credit accounting, PDF exclusion,
provider-quota error handling and the paid search benchmark.
