"""Firecrawl product discovery. Structured context is passed on stdin by the API.
Standalone usage remains: python firecrawl_proxy.py search "Brand identifier".
"""
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from service.product_identity import check_candidate, build_queries
from service.discovery_urls import candidate_url_key
from service.candidate_priority import discovery_priority, stop_broad_size_candidates
from service.firecrawl_usage import Meter, ProviderStopped, is_pdf
from service.product_media import product_image_url, merchant_url

API_URL = "https://api.firecrawl.dev/v2"

def scrape(url, headers, timeout=60, meter=None):
    if is_pdf(url) or not merchant_url(url):
        raise ValueError("PDF or UPC tracking URL is not a direct product page")
    meter = meter or Meter()
    payload = {
        "url": url,
        "formats": ["markdown", {"type": "json",
            "prompt": "Extract ONLY the current product's title, brand, manufacturer reference/MPN, SKU, UPC/GTIN, description, materials, gemstones and selected variant size (size field; null when ambiguous). Exclude navigation, recommendations and brand-wide ethical sourcing claims. Copy identifiers exactly; use null when absent.",
            "schema": {"type": "object", "properties": {
                k: {"type": ["string", "null"]} for k in
                ("product_title", "brand", "mpn", "sku", "upc", "description", "materials_text", "size")
            }}}, {"type": "product"}],
        "parsers": [], "onlyMainContent": True, "waitFor": 3000, "blockAds": True,
        "location": {"country": "US", "languages": ["en-US"]}
    }
    body = meter.post("scrape", headers, payload, timeout)
    data = body.get("data") or {}
    metadata = data.get("metadata") or {}
    if "pdf" in str(metadata.get("contentType", "")).lower() or is_pdf(metadata.get("sourceURL") or url):
        raise ValueError("PDF response rejected")
    extracted = data.get("json") or {}
    # Only raw page text is allowed to confirm identity. Generated extraction alone
    # must not turn an unverified candidate into an accepted product.
    raw = data.get("markdown") or ""
    description = "\n".join(str(extracted.get(k) or "") for k in
                            ("product_title", "description", "materials_text"))
    images = []
    image_evidence = []
    product = data.get("product") or {}
    # Reject ambiguous multi-variant galleries rather than mix different products.
    variants = product.get("variants") or []
    if len(variants) == 1:
        for image in variants[0].get("images") or []:
            value = image.get("url", "") if isinstance(image, dict) else image
            if product_image_url(value) and value not in images:
                images.append(value)
                image_evidence.append({"url": value, "source": "product_variant", "source_page": url})
    if not images:
        og = (data.get("metadata") or {}).get("og:image")
        if product_image_url(og):
            images.append(og)
    return {"url": url, "description": description, "product_title": extracted.get("product_title") or "",
            "verification_text": raw, "product_size": extracted.get("size"), "identifiers": {k: extracted.get(k) for k in ("mpn", "sku", "upc")}, "images": images, "image_evidence": image_evidence}

def main():
    if len(sys.argv) < 3:
        raise ValueError("Usage: firecrawl_proxy.py search|scrape <query|url>")
    command, param = sys.argv[1:3]
    context = json.loads(sys.stdin.read()) if len(sys.argv) > 3 and sys.argv[3] == "--context" else None
    key = os.environ.get("FIRECRAWL_API_KEY")
    if not key:
        raise ValueError("Set FIRECRAWL_API_KEY env var")
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    if context is None:
        # Compatibility for interactive CLI, but callers should provide structured context.
        brand, _, identifier = param.rpartition(" ")
        context = {"brand": brand, "vendor_item_number": identifier}
    meter = Meter(context.get("trace_id"))
    deadline = time.monotonic() + 420
    urls, seen, rejected, errors = [], set(), [], []
    result_metadata = {}
    record = context.get("upc_record") or {}
    if command == "scrape":
        urls = [param]
    elif command == "search":
        # Gather multiple search queries before selecting a page; never accept result #1 blindly.
        for offer in record.get("offers", [])[:3]:
            link = offer.get("link", "")
            if merchant_url(link) and not is_pdf(link):
                key = candidate_url_key(link)
                if key not in seen:
                    urls.append(link)
                    seen.add(key)
                else:
                    meter.event("candidate_skipped", url=link, reason="duplicate_tracking_url")
        for query in list(dict.fromkeys(build_queries(context)))[:4]:
            if time.monotonic() > deadline - 60:
                break
            try:
                body = meter.post("search", headers, {"query": query, "limit": 5, "country": "US"}, 30)
                for result in (body.get("data") or {}).get("web") or []:
                    url = result.get("url", "")
                    path = urlparse(url).path.lower()
                    if is_pdf(url) or not merchant_url(url) or any(
                        part in path for part in ("/collections", "/search", "/blog", "/news", "/category")):
                        continue
                    key = candidate_url_key(url)
                    metadata = result_metadata.setdefault(key, {})
                    for name in ("title", "description"):
                        if not metadata.get(name) and isinstance(result.get(name), str):
                            metadata[name] = result[name][:2000]
                    if key not in seen:
                        urls.append(url)
                        seen.add(key)
                    else:
                        meter.event("candidate_skipped", url=url, reason="duplicate_tracking_url")
            except requests.RequestException as exc:
                errors.append(str(exc))
    else:
        raise ValueError("Unknown command")
    if command == "search":
        urls.sort(key=lambda url: discovery_priority(context, url, result_metadata.get(candidate_url_key(url))))
    size_conflicts_seen = 0
    for url in urls[:5]:
        priority = discovery_priority(context, url, result_metadata.get(candidate_url_key(url)))
        if command == "search" and stop_broad_size_candidates(size_conflicts_seen, priority):
            meter.event("candidate_skipped", url=url, reason="repeated_wrong_size_budget", priority=list(priority))
            continue
        meter.event("candidate_ranked", url=url, priority=list(priority))
        remaining = deadline - time.monotonic()
        if remaining < 5:
            break
        try:
            item = scrape(url, headers, timeout=min(60, remaining), meter=meter)
            identity = check_candidate(context, item)
            meter.event("candidate", url=url, **identity)
            if identity["verified"]:
                item.pop("verification_text", None)
                item["identity"] = identity
                print(json.dumps({"data": [item], "rejected": rejected, "errors": errors}))
                return
            rejected.append({"url": url, **identity})
            if identity.get("base_model_confirmed") and "selected_size_conflict" in identity.get("reason_codes", []):
                size_conflicts_seen += 1
        except (requests.RequestException, ValueError, TypeError) as exc:
            errors.append(str(exc))
    if errors and not rejected:
        raise RuntimeError("Product discovery failed: " + errors[-1])
    print(json.dumps({"data": [], "rejected": rejected, "errors": errors}))

if __name__ == "__main__":
    try:
        main()
    except ProviderStopped as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(3)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)


