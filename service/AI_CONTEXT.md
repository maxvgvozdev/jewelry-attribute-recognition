AI_CONTEXT.md: Project Context: Jewelry & Watch Attribute Recognition API
1. How to Transfer Context to a New Chat
To resume work on this project in a new AI chat (without losing state), paste this AI_CONTEXT.md file first. Then, paste the contents of the following files from your GitHub repository:

service/api.py (Main FastAPI application, Pydantic models, PDF parsing, BC365 strict validation logic, Text Heuristics).
service/firecrawl_proxy.py (Standalone script for Firecrawl V2 web search/scraping).
service/vision_client.py (Client for communicating with Spark AI / Ollama. Forces "format": "json").
service/config.py (Vision AI extraction prompts for both Jewelry and Watches).
service/requirements.txt (Python dependencies).
service/deploy.ps1 (PowerShell deployment script for Production).
service/deploy_test.ps1 (PowerShell deployment script for Testing).
Prompt to use in the new chat: "Here is my AI_CONTEXT.md file and the associated project code. Read this to understand our project state. Do not write any code yet, just acknowledge."

2. Overview
Goal: A FastAPI-based service that extracts specific jewelry AND watch attributes for Microsoft Dynamics 365 Business Central (BC365). It uses web scraping (Firecrawl) and AI Vision models (Ollama) to analyze product images and text.Target Stack: Python 3, FastAPI, Uvicorn, PyMuPDF, Pillow, Firecrawl API, Ollama (remote Vision AI on "Spark").Deployment: All source changes are made in GitHub first, then pulled and deployed on a Windows Server 2025 via PowerShell scripts that pull code and restart Scheduled Tasks.

3. Dual-Instance Architecture (Server Setup)
To develop new features safely, the Windows Server runs two instances of the service simultaneously:

Production Instance: Folder: C:\Deploy\jewelry-attribute-recognition\service | Port: 8000 | Script: deploy.ps1 | Task: JewelryAgentAPI (Live BC integration).
Test Instance: Folder: C:\Deploy\jewelry-attribute-recognition-test\service | Port: 8001 | Script: deploy_test.ps1 | Task: JewelryAgentAPI_Test (Used for testing new features).
4. Business Workflow (BC Integration)
This service operates in a 2-step workflow orchestrated by Microsoft Business Central:

STEP 1: Invoice Parsing (POST /api/invoice/parse) - BC sends a vendor invoice PDF. Service extracts Vendor Info, Line Items, and pre-filled attributes. The AI is prompted to identify if the line item is jewelry or watch.
STEP 2: Item Enrichment (POST /api/jewelry/recognize) - BC sends Item Number, Brand, URL, Category, and pre-filled attributes. Service scrapes web/images and fills missing attributes.
5. Key Logic & Business Rules
Category Routing: api.py routes logic based on a category field (jewelry or watch). This determines which Pydantic model, Vision prompt, and BC365 validation map is used.
Strict Validation: The AI's output is forced to match exact BC365 master data strings. Case-insensitive exact matching, then longest substring match. If no match, returns null. Handled by _normalize_to_bc365().
Invoice Pre-fill Priority: Pre-filled attributes from Step 1 are locked in first. Vision AI in Step 2 only fills missing fields.
Text Heuristics Fallback: _build_watch_attributes_from_text_and_vision contains heavy regex and keyword matching (e.g., "PINK GOLD & ST CASE" -> Rose Gold and Stainless Steel). If the Vision AI fails or hallucinates, the text heuristics will override it using the Firecrawl web text.
Smart JSON Repair: _extract_json_from_text can repair truncated JSON objects returned by the Vision AI by automatically appending missing closing braces.
Smart PDF Filtering (_render_pdf_to_images): Skips legal/T&C pages and limits to 2 pages to prevent AI timeouts.
Vision AI: Uses default:latest (local Qwen multimodal on Spark) for both PDF parsing and image analysis. vision_client.py enforces "format": "json" to prevent LLM conversational rambling. Timeout is 600s.
6. BC365 Schema: Jewelry (31 Attributes)
Extracts: metal_type, metal_color, stone_primary_color, product_type, gender, center_stone_type, center_stone_shape, side_stone_1_type, side_stone_1_shape, side_stone_2_type, side_stone_2_shape, engagement_set_type, engagement_ring_type, wedding_band_type, wedding_band_setting_type, wedding_band_stone_continuity, fashion_ring_type, earring_type, necklace_type, bracelet_type, accessory_type, theme, occasion, jewelry_shape, motif, finishing_type, estate_period, holiday_code, chain_type, clasp_type, earring_back.

7. BC365 Schema: Watches (40+ Attributes & Valid Options)
Extracts: functions_complications, watch_style, movement_type, display_type, case_diameter, case_thickness_mm, case_shape, dial_color, case_back, dial_motif, watch_display_number_type, dial_embellishment, case_material, strap_bracelet_type, strap_bracelet_material, case_color, strap_color, strap_secondary_color, strap_bracelet_width_mm, crystal_material, special_functions, power_reserve_hour, water_resistance_m, clasp_type, watch_brand, watch_collection, bezel_type, winding_crown, calibre, precision, certification, gender, msrp_price, year_produced, limited_production, watch_size, treatment.

Valid Watch Options (Strict BC365 Mapping):

functions_complications: Date, Day, Centre Hour, Instantaneous Date, Minute and Second Hand, Stop-seconds for precise time setting, Power Reserve, Month, Moon Phase, Second Hand, Chronograph, Chronometer, minute repeater, perpetual calendar, alarm, split chronometer, annual calendar, tourbillon, GMT, World Time
watch_style: Casual, Dress, Fashion, Luxury, Sport, Diver, Pocket
movement_type: Automatic, Hand, Quartz, Manual, Spring Drive, Self Winding, Solar, Eco-Drive, Mechanical/Manual, Automatic AND Manual, Automatic/Self Winding
display_type: Analog, Analog/Digital, Digital, LED, 1 Subdial, 2 Subdial, 3 Subdial
case_shape: Heart, Oval, Rectangular, Round, Square, Tonneau, Triangular, Cushion, Other
dial_color: Beige, Black, Blue, Blue/Black, Blue/Red, Brown, Burgundy, Champagne, Chocolate/Black, Gold, Gray, Green, Ivory, Maroon, Not Applicable, Navy Blue, Onyx, Orange, Pink, Purple, Red, Rose Gold, Silver, Turquoise, Violet, White, Yellow, Yellow Gold, Slate, Red Grape, Black Mother of Pearl, Blue Mother of Pearl, Cream, Golden, Grey Mother of Pearl, Multi Color, Pink Mother of Pearl, Skeleton, White Mother of Pearl, Diamond, Reverso
case_back: Closed, Open, Skeleton
dial_motif: Celebration, Eisenkiesel, Floral, Fluted, Meteorite, Mother Of Pearl, Palm, Pave Diamonds and Sapphires, Pave Diamonds, No Motf/Plain Color
watch_display_number_type: A/Dot, Arabic and Index, Arabic and Roman, Arabic, Colored Stone/Crystal, Diamond, Diamond and Arabic, Diamond and Dot, Diamond and Index, Diamond and Roman, Digital, Dot, Dot and Index, Index and Colored Stone/Crystal, Index and Roman, Index, Roman and Colored Stone/Crystal, Roman, Dot and Roman
dial_embellishment: Crystal, Diamonds, Gemstone, Glitter, Pearl, Rhinestone, Stud
case_material: Gold 14K, Gold 18K, Platinum, Silver, Stainless Steel, Rolesor 18 Carat, Rolesium Platinum, Titanium, PVD, Bronze, Breitlight, Ceramic, Carbon Fiber, Diamond Like Carbon, Platinum and Stainless Steel, Polymer/Plastic, Rose Gold, Rose Gold and Platinum, Rose Gold and Stainless Steel, Rose Tone, Rose Tone and Stainless Steel, Stainless Steel and Blue Tone, Stainless Steel and Black PVD, Stainless Steel and Brass, Stainess Steel and Bronze, Stainless Steeel and Black Tone, Stainless Steel and Ceramic, Stainless Steel and Carbon Fiber, Stainless Steel and Titanium Coating, Tungsten Carbide, Tantalum, White Gold Rhodium Plated, White Gold Rhodium Plated and Platinum, White Gold Rhodium Plated and Stainless Steel, Yellow Gold, Yellow Gold and Platinum, Yellow Gold and Stainless Steel, Yellow Tone, Yellow Tone and Stainless Steel, Ceratanium
strap_bracelet_type: Bangle, Bracelet, Bracelet and Strap, Cuff, Strap, Bracelet and 2 Straps, Strap Set of 2, Strap Set of 3, Strap Set of 5
strap_bracelet_material: Gold 14K, Gold 18K, Alligator Leather, Platinum, Leather, Silver, Stainless Steel, Rolesor 18 Carat, Rolesium Platinum, Titanium, Calfskin, Sharkskin, Ostrich, Crocodile, Elastomer, Silicone, Rubber, Nylon, Cloth, Canvas, Lizard, Pig, Kevlar, Cordura, Carbon Fiber, Lamb Skin, Ceramic, Appleskin, Fabric, Fabric and Leather, Grosgrain, Leather and Nylon Set of 2, Grain, Microfiber, PVD, Satin, Snakeskin, Textile, Vegan Leather, Oysterflex, cord, Bronze, Diamond Like Carbon, Platinum, Polymer/Plastic, PVD, Rose Gold, Rose Gold and Platinum, Rose Gold and Stainless Steel, Rose Tone, Rose Tone and Ceramic, Rose Tone and Stainless Steel, Sterling Silver Plated Product, Stainess Steel and Blue Tone, Stainless Steel and Black PVD, Stainless Steel and Brass, Stainess Steel and Bronze, Stainless Steel and Black Tone, Stainless Steel and Ceramic, Stainless Steel and Carbon Fiber, Stainless Steel and Titanium Coating, Stainless Steel, Tungsten Carbide, Titanium, Tantalum, White Gold Rhodium Plated, White Gold Rhodium Plated and Platinum, White Gold Rhodium Plated and Stainless Steel, Yellow Gold, Yellow Gold and Platinum, Yellow Gold and Stainless Steel, Yellow Tone, Yellow Tone and Stainless Steel
case_color: Black, Brown, Red, Rose, White, Yellow, Yellow-White, Blue, Golden, Gray, Green, Multi Colored, Orange, Pink, Purple, Rose-White
strap_color: Black, Brown, Blue, Red, Rose, White, Yellow, Golden, Gray, Green, Multi Colored, Orange, Pink, Purple
strap_secondary_color: Black, Blue, Brown, Cream, Golden, Gray, Green, Orange, Pink, Purple
crystal_material: Glass, Plastic, Sapphire, Synthetics Sapphire
special_functions: Activity tracker, Alarm, Altimeter, Back light, Barometer, Calculator, Calendar, Calories counter, Camera, Chronograph, Compass, Countdown, Distance tracking, Email, GPS, Heart rate monitor, Lap timer, Messages, Multi time zone, Music player, Night light, Pedometer, Phone, Pulse monitor, Sleep monitor, Social media, Solar powered, Stop watch, Voice control, Web search
clasp_type: Butterfly Deployant, Hidden Folding (Crown), Non-Closure, Pin Buckle, Sliding Buckle, Velcro Strap
bezel_type: Compass, Countdown, Count Up, Diamond, Fluted, GMT, Pattern, Plain, Rolex Ring Command, Slide rule, Tachymeter, Ceramic, Numbered
winding_crown: Domed, Triplock, Twinlock
gender: Baby, Gents, Ladies, Unisex
limited_production: Yes, No
watch_size: L, M, S, XL, XS, miniText/Numeric Fields: case_diameter, case_thickness_mm, strap_bracelet_width_mm, power_reserve_hour, water_resistance_m, calibre, precision, certification, msrp_price, year_produced, treatment, watch_brand, watch_collection
8. Rules for AI Assistant
Always maintain the strict BC365 schema for BOTH jewelry and watches. Do not invent new fields or valid options.
Preserve the _normalize_to_bc365 strict matching logic.
Ensure firecrawl_proxy.py remains a standalone script executed via subprocess.run.
When writing AL code for Business Central, always use HttpClient.Timeout(600000).
Vision prompts should be kept concise to avoid token truncation. Rely on Python's _normalize_to_bc365 for strict mapping, not the prompt itself.
Text heuristics in _build_attributes_from_text_and_vision are critical for handling messy vendor invoice abbreviations and should override Vision AI output when high-confidence keywords are found.
9. Current State & Progress
Jewelry Step 1 & 2 are fully working on Production (Port 8000).
Watch Step 1 & 2 are fully implemented and validated on the Test Instance (Port 8001).
The Watch schema (40+ attributes), strict validation, text heuristics fallback, and JSON repair logic are all functioning perfectly.
NEXT PHASE: Deploy the Watch features to Production using deploy.ps1.


10. VPN migration status (2026-10-29)
See ARCHITECTURE_AND_DEPLOYMENT.md, VPN migration section, for current operational instructions. Administrator-managed VPN replaces Tailscale: Windows 10.77.0.1 -> Spark http://10.77.0.2:11434. TCP, /api/tags and text generation on default:latest passed. Image inference and full BC checks remain pending. No HTTPS is planned inside this encrypted VPN. BC and API will share the company server; host-local BC calls may use loopback HTTP. Migration to the company server is pending. Use Scheduled Tasks, not the legacy pywin32 service. start_api.cmd sets VPN URL and the instance port explicitly; configure_task.ps1 updates an existing stopped task with XML backup. Validate Test (8001) before changing the BC-connected Live task (8000). Existing model/provider/credentials and API contracts are preserved. Earlier statements that all functionality is fully validated are historical notes, not acceptance of this migration.


11. Product search update
BC integration is assumed correct. Exchange schemas remain unchanged, including invoice output. Search and candidate verification now use existing pre_filled_attributes along with brand/vendor_item_number/upc_code; no new public fields. Prioritize explicit BC/invoice attributes over page/Vision values. See integration_with_BC.md for stricter no-match behavior and test requirements. Changes are pending test deployment.


12. UPCitemdb integration update
Use the structured official lookup API, free trial by default (optional server-side UPCITEMDB_API_KEY for an existing paid account). Exact barcode and brand/context checks gate secondary UPC data. Use model/title/merchant links in discovery; verified UPC description/images can provide fallback. Keep all BC request/response models unchanged and explicit prefill priority intact. See integration_with_BC.md for cache, quotas, validation and deployment limitations. No confirmed UPC record was obtained for the sample 825429254069 during development.


13. Invoice parsing correction (pending test deployment)
Invoice-only rules preserve mixed silver/gold codes, parse explicit gold color suffixes, prevent substrate materials from entering stone fields, prefer item watch brand over supplier group, and surface review conditions. Existing BC exchange models are unchanged. See INVOICE_PARSING_NOTES.md. Local regression tests pass; literal SKU prompt guidance does not guarantee OCR accuracy and no SKU substitutions are hard-coded. Re-run affected invoices on 8001 before paid Firecrawl tests. Credit accounting, PDF exclusion and quota-error handling remain pending.


## Firecrawl cost benchmark

See `FIRECRAWL_BENCHMARK.md`. Per-product UUID traces correlate recognition with
provider-reported credits in `logs/firecrawl_usage`. Unknown costs stay unknown.
Run `scripts/benchmark_recognition.py` on the API server, first five reviewed inputs,
then review quality/cost before continuing. PDF parsing is disabled; provider
quota/auth/rate-limit failures stop discovery and return HTTP 503. BC JSON models
remain unchanged. Private invoice/request samples must not be committed.

First Firecrawl trial reconciled at 16 credits but had no usable product images.
Follow-up deduplicates search queries, skips UPCitemdb tracking URLs before paid
scrapes, filters obvious site artwork/SVGs and permits UPC gallery fallback. Enrichment
fills explicit gold color independently of locked fineness and excludes structural
materials from inferred gemstone fields. Repeat one product on test before resuming
the batch. Missing provider billing remains unknown even after this single successful
account reconciliation. See FIRECRAWL_BENCHMARK.md.


## Gallery identity correction (supersedes UPC image fallback)

The repeat benchmark used 9 credits but mixed unrelated UPC photographs, so quality
was not accepted. Exact UPC/brand match does not validate the image array. Vision now
requires internal provenance tying each image to the single-variant gallery of a
verified product page; UPC-only and Open Graph pictures are excluded. Return text and
prefill with low confidence if a bound gallery is absent. Unknown view angles use the
existing `additional` value. No new BC fields or paid discovery/model calls are added.
Clear inferred gemstone color/shape when no gemstone type is established, preserving
explicit prefill. See FIRECRAWL_BENCHMARK.md for one-item retest and limitations.

## Candidate deduplication and category inference

Current first-five sample cost: 87 credits, all text-only partial results (not a
complete recognition cost estimate). Deduplicate candidate URL keys by removing
known ad tracking parameters only; preserve product queries and hash routes and
fetch the first original URL. Journals now include structured rejection reasons,
brand/context checks and raw-vs-product identifier match lists. No identity rule
relaxation. Clear inferred category-specific fields when product_type is incompatible,
but retain explicit non-null BC/invoice values. Pavé/halo alone cannot establish
side stones. See FIRECRAWL_BENCHMARK.md. Continue next five untested items after test
deployment and fresh balance capture; no paid requests are made in development.

## Variant, standalone accessory and mixed-metal correction

Items 6–10 consumed 49 credits (725 remaining at checkpoint); one gallery had a
sibling color variant. Vision eligibility now requires a verified gallery plus the
full preferred manufacturer/vendor reference in each image basename; style-only,
opaque and on-model images are excluded. This intentionally reduces coverage and
is not a visual guarantee. Silver + explicit 14K/18K gold maps to mixed-metal codes;
qualified stone color is separate from gold color. At the final workflow boundary,
standalone pendant/amulet chain exclusions clear inferred chain/clasp fields, retaining
non-null prefill. Unassigned gemstone mentions go into confidence.notes without
inventing roles. No BC JSON schema changes. 99 offline tests and archived-text replay
pass; no paid development calls. Test only items 6–7 after deployment before resuming
untested samples; see FIRECRAWL_BENCHMARK.md.

## Bounded discovery recovery and explicit text details

Full sample checkpoint: 19 distinct attempts, 208 credits, 11 HTTP 200 (mostly partial),
8 HTTP 404. Including prior repetitions: 257 credits, account checkpoint 629. Coverage
is confounded with identifier formats and UPC availability; do not equate 404 to no
public information. Add Lashbrook/LAGOS base-model discovery but accept split model/
size only with raw + product ID agreement and explicit selected size evidence in
both layers. Exact colon/decimal references supported; wrong size still rejects.
Supplier-free exact queries for Quality Gold/Stuller are discovery only, not brand
proof. Four-search/five-page bounds retained. Text fills explicit clasp/chain/shape,
with prefill priority and standalone exclusions intact. One verified Vision image
by default; VISION_PRODUCT_IMAGE_LIMIT=3 opts back into up to three. 113 offline tests
pass; actual yield, cost, speed and detail tradeoff need targeted server retests.
No BC JSON models change. See FIRECRAWL_BENCHMARK.md.

## Ranked candidates and wrong-size budget

Account checkpoint: 580 credits. Three targeted follow-ups consumed 49 credits
(amulet 13, Lashbrook 27, Quality Gold chain 9); these are repeats, not new samples.
Rank discovery by full reference, model plus requested size, then base model using
URL/title/snippet hints. Hints never establish identity. Add a size-focused fallback
inside the four-query budget. After two scraped, confirmed base-model size conflicts,
skip remaining broad leads; exact-reference/target-size leads remain eligible.
This trades recall for bounded cost when the correct size lacks search hints.
Existing five-page cap, identity gates and BC JSON contracts remain unchanged.
Journal candidate_ranked and repeated_wrong_size_budget events explain decisions.
Explicit cut text can fill center shape only with an established named gemstone
and no other distinct gemstone mention; explicit finishes are also supported.
Locked BC/invoice values win. 122 offline tests pass; no paid development calls.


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
