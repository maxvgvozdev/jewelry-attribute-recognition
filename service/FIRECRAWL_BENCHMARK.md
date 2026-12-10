# Firecrawl: measured cost per product

The BC request and response JSON structures are unchanged. Recognition accepts an
optional UUID `X-Recognition-Trace` header. The benchmark generates one per product.
Every paid call is journaled under `service/logs/firecrawl_usage/<trace>.jsonl`.
The journal stores search/scrape calls, elapsed time, provider HTTP status,
reported credits and candidate acceptance. It does not store API keys or page bodies.
Missing billing data is **unknown**, never zero. A request without a recorded response
also has unknown cost (it may have been billed).

Known PDF paths are rejected before scraping. All scrapes send `parsers: []`,
preventing per-page PDF parsing after redirects. PDF responses are rejected.
Provider 401/402/403/429 stops discovery immediately and produces HTTP 503;
checked UPC data does not hide these errors. Other discovery failures retain the
existing behavior. A paid scrape of a rejected/wrong page still counts as cost.

## First run on the test Windows server

Update from GitHub after merging this change, using elevated PowerShell:

```powershell
cd C:\Deploy\jewelry-attribute-recognition-test\service
git status --short
# If the ONLY tracked modification is this runtime cache:
git restore -- __pycache__/vision_client.cpython-311.pyc
.\deploy_test.ps1
```

Do not restore source changes or delete runtime artifacts. Production task/port 8000
must remain untouched. Keep `FIRECRAWL_API_KEY` configured in the task's environment;
never paste the key into commands shared in chat.

Extract the downloaded reviewed sample archive to a local directory. Supply its
actual path below. Run the benchmark ON the API server, with no other recognition
requests during the run. Record the Firecrawl dashboard balance before and after
and use the same API-key/endpoint filters for reconciliation.

```powershell
.\.venv\Scripts\python.exe ..\scripts\benchmark_recognition.py `
  "C:\Temp\firecrawl_reviewed_sample\requests_reviewed_19.json" `
  --limit 5 --credit-stop 100
```

`--credit-stop` stops **between products** after the recorded total reaches the
threshold. It is not an account limit or a hard cap: the current product can exceed
it. No billing estimate is substituted for missing provider data. The script stops
before the next product on unknown billing, missing completion journal, transport
error, or quota/auth/rate-limit error. It never automatically retries. If it times
out, the server may still be processing: inspect API logs/task and account usage
before starting anything else. A stopped batch is not safe to restart blindly.

The terminal prints a ZIP path under `service/logs/benchmark_...zip` containing:

- Original request JSON and complete response for each attempted product.
- Per-call billing journals.
- `summary.csv` and `summary.json`: trace, SKU, status, elapsed seconds,
  known credits, unknown calls, and a pending manual quality verdict.

An HTTP 200 needs manual review of the actual page, images and attributes. HTTP 404
is a failed recognition, but its Firecrawl calls may still be charged. The reviewed
sample is based on invoices, not an export of live BC item cards; it measures this
sample's costs and cannot establish the average for all production items.

After reviewing the first five and reconciling credits, continue separately with
`--start 5 --limit 5`, then `--start 10 --limit 5`, then `--start 15 --limit 4`.
There are 19 reviewed product requests, not 25: the 25 invoices include duplicates
and non-product lines. Do not fabricate additional requests to reach 25.

## Cost calculations

Only calculate a complete total when all call costs are known and account usage
has been reconciled. Keep unknown rows separate. Report both:

- credits per attempted product = all test credits / all attempted products;
- credits per useful recognition = all test credits / manually accepted results.

The second number includes spending on failed searches. Also compare UPC-present,
UPC-absent and direct-source-URL cases, and report median / maximum per-product cost.
For a plan priced P with C included credits, nominal Firecrawl cost per useful
recognition is `(P / C) * measured credits per useful recognition`. Monthly capacity
is approximately `C / measured credits per useful recognition`, with a reserve for
retries, changes in site blocking and other users. Actual subscription outlay also
depends on unused credits and overages. Local Vision compute and other services
are outside the Firecrawl calculation.

Pricing references (verify at purchase):
https://docs.firecrawl.dev/billing
https://docs.firecrawl.dev/features/search
https://docs.firecrawl.dev/advanced-scraping-guide

Development validation uses mocked HTTP only; no paid benchmark is run in CI.

## First measured trial and follow-up

The first attempt used 16 credits according to both the account balance difference
and the known journal total. Two HTTP 500 calls omitted billing data; reconciliation
showed no additional debit in that isolated trial. This does NOT establish that all
future HTTP 500 responses are free, so missing costs still stop the benchmark.
The result had no usable product images and requires quality review; do not use
16 credits as the production average cost per accepted recognition.

Follow-up removes duplicate queries after UPC model insertion, skips UPCitemdb
`/norob/` tracking links before paid scraping (direct merchant links and checked UPC
text/images remain available), and filters obvious logos/banners/SVGs before Vision.
A filtered page gallery can fall back to the matched UPC image list. Redirected SVG
responses are rejected before inference. These checks do not prove that every
remaining image depicts the exact product; absence of suitable images remains a
low-confidence result, not a fabricated gallery.

Gold color can now fill an empty field independently of prefilled fineness, using
explicit White/Yellow/Rose Gold text. Fineness alone does not imply yellow. Structural
materials such as forged carbon do not become gemstones through web text or Vision;
explicit non-null BC/invoice attributes retain priority. JSON exchange models stay
unchanged. Deploy to test and repeat ONLY the first item (`--limit 1`) from the same
reviewed input before continuing the remaining items. Record a fresh starting balance.


## Gallery identity correction after the second trial

The repeat trial reported 9 known credits, no unknown call costs and 618.16 seconds
elapsed. The account moved from the previously recorded 870 to 861. Four Firecrawl
calls took about 12 seconds; the remaining time was after discovery, including image
processing. The UPC image array contained a visibly different product according to
its URL description. Therefore this is not an accepted full recognition or a reliable
production average. The 44% credit reduction alone does not establish usable quality.

This correction supersedes the earlier UPC gallery fallback: an exact barcode record
can supply checked text, query terms and merchant leads, but does not authenticate its
images. Only images bound to the single-product-variant gallery of the verified page
are eligible for Vision. UPC arrays and generic Open Graph images have no such binding
and are excluded, even if their filenames appear to contain the requested reference.
The internal proxy now carries image source/page provenance; no BC fields are added.
Image order does not prove front/side angles, so unspecified views use `additional`.

The association check reduces contamination; it is not visual proof that provider
product extraction is perfect. Pages lacking a bound gallery return text/prefill-only
attributes and an explanation in confidence.notes, with low confidence. No extra paid
Firecrawl calls or speculative Vision identity checks are added to recover an image.
Unfilled gemstone colors/shapes are cleared when no gemstone type is established;
non-null BC/invoice values remain authoritative.

After deploying, repeat only the first item with `--limit 1` and record a fresh account
balance. Expect that this item may return zero images until a product-bound gallery is
available. Check that inappropriate UPC photos no longer reach Vision and that the
text-only result does not invent gemstone color or surface finish. Review this outcome
before resuming the remaining sample; do not call a text-only result a complete visual
recognition. Existing unknown-billing stops and BC timeout limitations remain.

## First five current-version attempts and next correction

The first five distinct sample items consumed 87 credits (9, 11, 33, 23, 11),
mean 17.4 and median 11 credits per attempt. These are text-only partial results;
none had an accepted gallery. They do not measure full visual recognition cost or
cost per manually accepted complete product. The latest four-item batch consumed
78 credits, fully reconciled against the account balance. The current checkpoint
is 774 credits, subject to other account activity.

One expensive item fetched the same merchant page twice with different srsltid
parameters. Candidate keys now remove known tracking parameters only, preserving
product path queries, variant/size parameters and hash product routes. Fetch the
first original URL; duplicate candidates are skipped before paid scraping. Removing
one duplicate can allow a different unique candidate into the five-page limit, so
this change is not a guaranteed reduction in the total cost of every request.

Candidate journal entries now record structured reason codes, raw-page identifier
matches, extracted-product identifier matches, brand checks and conflicts. This
explains rejections without logging complete page bodies or weakening identity
checks. A successful scrape of a rejected page can still cost credits.

The batch also exposed wedding-band settings on bracelets/pendants and automatic
duplicate Diamond roles. Final inferred category-specific attributes are now gated
by product_type, including Vision output. Explicit non-null prefill is preserved.
Pavé/halo alone no longer establishes a second stone. An explicit side/accent role
is required for text inference of side_stone_1_type. Plural gemstone mentions such
as diamonds remain recognized. No BC models change.

After deploying this correction, continue with the next five untested requests
(`--start 5 --limit 5 --credit-stop 100`) after recording a fresh balance. No need
to repeat the same first five just to measure these changes. Review the next ZIP
before continuing. Test development uses offline fixtures and consumes no credits.

## Variant and bundle correction after items 6–10

The next five attempts used 49 credits (13, 11, 11, 14, 0), reconciled from 774 to
725. The ten distinct sample attempts total 136 credits, or 13.6 per attempt, across
changing versions. This is not the cost of a correct complete recognition: there
were text-only results, two HTTP 404s and a contaminated visual result.

The visual result used a sibling color variant from the verified page's gallery.
Now require BOTH product-gallery provenance and the full supplied manufacturer
reference (preferred) or vendor reference in the image basename. Do not remove SKU
suffixes to make a style-only image match. Recognized item-only view suffixes may
follow the exact reference; on-model, opaque and ambiguous extra-size filenames are
excluded before download/Vision. No additional provider/model calls are used for
this filter. Filename corroboration is not a visual identity guarantee, and this
strict policy may reject genuine photos. Do not claim improved gallery coverage.

For text enrichment, silver with explicit 14K/18K gold keeps both components using
existing BC codes. Explicit named-stone color (e.g. Blue Topaz) is distinct from gold
color. A pendant/amulet described as standalone or chain-excluded cannot acquire
inferred chain/clasp attributes from a display chain; clear these at the final
workflow boundary. Non-null BC/invoice attributes remain authoritative. Additional
mentioned gemstones without an established center/side role go into existing
confidence.notes, not guessed fields. Request/response JSON structures stay unchanged.

Validation: 99 offline tests and Python compilation. Saved text from items 6–8 was
replayed without new model/provider calls: blue stone color, mixed silver/gold and
excluded chain fields behave as expected. No private payloads were committed.
After test deployment, repeat only items 6–7 (`--start 5 --limit 2 --credit-stop 40`)
from the reviewed file, after checking the fresh balance (last checkpoint 725).
Inspect the ZIP before continuing remaining untested items 11–19. The two-item run
is a targeted regression check and must be kept separate from distinct-item averages.

## Discovery recovery after the full sample

All 19 distinct inputs were attempted across evolving versions: 208 credits, 11
HTTP 200s (mostly partial), 8 HTTP 404s. Including earlier repeated checks consumed
257 credits from 886 to 629. This is not a validated full-recognition cost estimate.
An independent public web check found documentation for several failed base models;
missing exact query matches do not establish that a brand has no internet coverage.

Next version adds bounded base-model discovery for numeric size suffixes on Lashbrook
and LAGOS, and supplier-free exact-reference queries for Quality Gold/Stuller. Model
family pages remain insufficient by themselves. Require the model in raw text AND
product IDs and the exact requested size in extracted selected-product data AND a
single explicit raw size label. Contradictory selected size rejects even a matching
full SKU. No generic SKU suffix removal or size guessing. Exact literal references
containing colons/decimal sizes also match correctly. The original brand/context
gates and full-reference image eligibility are retained. Broader discovery may add
cost to formerly empty searches; it is not a promised savings feature.

Explicit jewelry text rules fill supported clasp/chain/shape values, preserve locked
prefill, and still clear excluded display-chain fields. Vision uses one verified
image by default; VISION_PRODUCT_IMAGE_LIMIT=3 restores up to three. Fewer views may
reduce extracted detail. The change reduces call count, not a guaranteed latency.
No remote model/provider calls are used in development; 113 offline tests pass.

After deployment, target previously failed cases (e.g. one Lashbrook and Stuller)
and the chain with an explicit Lobster Clasp before paying to repeat all 19. Record
new balances and keep these regression attempts separate from distinct-item totals.
Actual yield/cost and model latency remain unmeasured for this version. Supplier-free
searches cannot alone validate a rebranded product; supplier feeds, exact barcode
cross-references or another authoritative relationship are still needed for those
cases. If information truly does not exist publicly, use BC/invoice data or supplier
material rather than invent attributes. BC JSON schemas remain unchanged.

## Targeted follow-up and next cost check

Latest repeats: D1886688ALZ 13 credits / 202.59 seconds, TA7B-10.25 27 credits /
48.14 seconds (404), LCB080-24 9 credits / 6.14 seconds. Balance 629 to 580 agrees
with journal totals. Including repeats: 26 attempts / 306 credits since 886.
These totals span changing implementations and do not measure accepted-result cost.

New ranking checks exact references and model/size hints before broad candidates.
Search titles/snippets only order discovery; all existing identity checks remain.
A size-focused fallback stays inside four searches. After two confirmed base-model
wrong-size pages, remaining broad pages are skipped before scraping, with
repeated_wrong_size_budget journal events. Specific reference/size leads remain
eligible. A correct variant without search hints may be missed by this cost guard.
No live savings claim: 122 offline tests cover ranking, mocked paid-call boundaries,
locked attributes and explicit cut/finish extraction. One-image default unchanged.

After deployment, repeat only item 13 using --start 12 --limit 1 --credit-stop 30.
Record the balance first (last reported 580), inspect ZIP, rejected candidates and
skip events, then reconcile actual debit. The credit-stop option is checked between
products, not a hard provider spending cap. Do not repeat all 19 yet.


## Size-budget correction after the 551-credit checkpoint

The TA7B-10.25 retest consumed 29 credits (4 search, 25 scrape), returned 404
in 49.56 seconds, and moved the account from 580 to 551. All five candidates
received tier-1 hints, so the previous budget exception bypassed the stop. Three
confirmed base-model pages selected size 10, not 10.25; two other pages did not
confirm the model. Search hints are not reliable selected-size evidence.

Superseding the earlier exception: after two confirmed base-model selected-size
conflicts, skip ALL remaining discovery candidates regardless of hint priority.
The five-page ceiling remains, so this is not a universal two-scrape or credit cap.
A later correct candidate may be missed. Direct source-URL validation is unchanged.
Offline replay of this journal implies 14 credits instead of 29 with the same 404;
this is a counterfactual, not measured live savings. No paid retest is required
for this control-flow regression. BC JSON and prefill priority stay unchanged.


## Offline archived-text replay (10 December)

Replayed the latest 11 HTTP-200 evidence texts without discovery, image download
or Vision; this is not a new end-to-end recognition benchmark. Ten are text-only
saved results; the amulet replay deliberately omits its earlier image analysis.
The replay preserves every non-null supplied BC/invoice value. Current rules add
Push clasp (item 2), Blue (3), Cushion (6), mixed STSILVER/14K and Curb chain (8),
and Heart shape (16). They remove inapplicable wedding-band settings (2/4/5) and
unsubstantiated side Diamond assignments (4/5).

The replay exposed a chain-rule ambiguity: 'Cable-like S-curves' was treated as
a Cable chain alongside the explicit Curb Chain label. Require a direct chain/link
construction label or the common 'Cuban with Lobster Clasp Chain' title form.
Conflicting explicit labels remain unresolved, locked values win. 124 offline
tests pass; no provider/model calls. Private requests/results are not committed.
Remaining watch evidence ('Carbon & Titanium, Nylon') lacks explicit component
labels; no new component assignments are guessed. No BC schema or enum changes.
Balance stays at the last reported 551; live behavior for this patch is unmeasured.


## Exact structured-variant image binding

Latest live checkpoint: item 8 returned STSILVER/14K and Curb in 25.53 seconds,
11 credits; account 551 to 540. It remained text-only. Prior archived provider
product payloads are unavailable, so photo coverage cannot be inferred offline.

The new gallery route uses deterministic Firecrawl product.variants entries:
require exactly one variant whose sku/mpn matches the complete preferred
manufacturer reference (or vendor reference), full reference in raw page text,
and no conflicting supplied UPC versus variant gtin. On an independently verified
page, this permits that exact variant's images even with opaque filenames and
other nonmatching variants present. Duplicate matching variants remain rejected.
No base-SKU truncation, UPC-only image binding, OG/UPC-gallery acceptance or Vision
identity guessing. The previous single-gallery/full-filename route stays available
without contradictory variant identifiers. Known artwork/on-model filenames are
excluded. This is structured association evidence, not a visual correctness guarantee.

media_extraction journal events record variant_count, exact_variant_count,
bound_image_count and binding method. No provider payload or private images are
committed. The existing scrape payload/call budget is unchanged; default one image
limits local inference. Newly eligible images can increase model latency.
133 offline tests pass, including opaque exact-variant galleries, conflicting UPC,
wrong reference/page, missing raw evidence, duplicate matches and legacy fallback.
No paid development calls or live coverage claims. BC JSON schemas, enums and
non-null prefill priority stay unchanged. After deployment, test one item only
and inspect the media journal before repeating any larger sample.

Provider schema reference: https://github.com/firecrawl/firecrawl/blob/main/apps/js-sdk/firecrawl/src/v2/types.ts
(ProductVariant: sku, mpn, gtin, images; ProductProfile: variants).
