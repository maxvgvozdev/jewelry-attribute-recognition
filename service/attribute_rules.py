"""Filter inferred category-specific fields without changing explicit BC values."""

import re

FIELD_PRODUCTS = {
    'wedding_band_': {'Wedding Bands'},
    'engagement_ring_': {'Engagement Rings'},
    'engagement_set_': {'Engagement Rings'},
    'fashion_ring_': {'Fashion Rings'},
    'earring_': {'Earrings'},
    'necklace_': {'Necklaces', 'Chain', 'Enhancers'},
    'bracelet_': {'Bracelets'},
    'accessory_': {'Accessories'},
}


def clear_inapplicable_fields(attributes, prefill=None):
    prefill = prefill or {}
    product = attributes.get('product_type')
    for key in attributes:
        if prefill.get(key) is not None:
            continue
        for prefix, products in FIELD_PRODUCTS.items():
            if key.startswith(prefix) and product not in products:
                attributes[key] = None
                break
    return attributes


def exclude_unbundled_chain(attributes, text, prefill=None):
    """An explicitly excluded display chain cannot supply product attributes."""
    prefill = prefill or {}
    excluded = bool(re.search(
        r"\bchain\s+(?:(?:is|sold)\s+)?(?:not\s+included|sold\s+separately)|"
        r"\b(?:pendant|amulet|charm)\s+only\b|\bwithout\s+(?:a\s+)?chain\b",
        text, re.I))
    if excluded and attributes.get('product_type') in ('Enhancers', 'Necklaces'):
        for key in ('chain_type', 'clasp_type'):
            if prefill.get(key) is None and key in attributes:
                attributes[key] = None
    return attributes


def unassigned_stone_notes(text, attributes, stone_options):
    """Retain known stones as notes when the public schema has no unassigned role."""
    assigned = {str(attributes.get(key) or '').lower() for key in
                ('center_stone_type', 'side_stone_1_type', 'side_stone_2_type')}
    mentions = []
    for stone in sorted(stone_options, key=lambda value: (-len(value), value)):
        lower = stone.lower()
        if lower in ('other gemstones', 'no stone', 'enamel', 'glass', 'resin (plastic)',
                     'forged carbon', 'carbon fiber', 'tantalum', 'titanium', 'zirconium'):
            continue
        if re.search(r'(?<![a-z0-9])' + re.escape(lower) + r's?(?![a-z0-9])', text.lower()):
            if not any(lower in known for known in mentions):
                mentions.append(lower)
    return ['Page mentions ' + name + '; stone role unconfirmed, existing assigned values retained.'
            for name in mentions if not any(name in value for value in assigned)]
