"""Filter inferred category-specific fields without changing explicit BC values."""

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
