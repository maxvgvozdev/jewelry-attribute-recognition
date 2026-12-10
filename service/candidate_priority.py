"""Search hints order discovery only; never establish product identity."""
import re
from urllib.parse import unquote
from service.discovery_urls import candidate_url_key
from service.product_identity import has_identifier
from service.reference_search import model_and_size


def discovery_priority(context, url, metadata=None):
    metadata = metadata or {}
    # Never count an advertising token as an item reference.
    text = ' '.join((unquote(candidate_url_key(url)), str(metadata.get('title') or ''),
                     str(metadata.get('description') or '')))
    full = any(has_identifier(context.get(key), text) for key in
               ('manufacturer_item_number', 'vendor_item_number', 'upc_code') if context.get(key))
    model, size = model_and_size(context)
    base = bool(model and has_identifier(model, text))
    size_hint = bool(size and re.search(r'(?<![\d.])' + re.escape(size) + r'(?![\d.])', text))
    tier = 0 if full else 1 if base and size_hint else 2 if base else 3
    brand_words = re.findall(r'[a-z0-9]+', str(context.get('brand') or '').lower())
    text_words = ' '.join(re.findall(r'[a-z0-9]+', text.lower()))
    brand_hint = bool(brand_words) and ' '.join(brand_words) in text_words
    return tier, 0 if brand_hint else 1


def stop_broad_size_candidates(size_conflicts_seen, priority):
    # Two independently scraped wrong-size pages are enough to stop broad
    # exploration. Still permit a remaining exact-reference/target-size lead.
    return size_conflicts_seen >= 2 and priority[0] > 1
