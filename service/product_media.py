"""Reject obvious site artwork before download or model inference."""
import re
from urllib.parse import unquote, urlsplit


def product_image_url(url):
    if not isinstance(url, str):
        return False
    parsed = urlsplit(url)
    path = unquote(parsed.path).lower()
    return (parsed.scheme in ('http', 'https') and bool(parsed.hostname)
            and not path.endswith(('.svg', '.ico', '.gif'))
            and not re.search(r'(^|[/_.-])(logo|logos|favicon|sprite|placeholder|banner)([/_.-]|$)', path))


def merchant_url(url):
    if not isinstance(url, str):
        return False
    parsed = urlsplit(url)
    host = (parsed.hostname or '').lower()
    return parsed.scheme in ('https', 'http') and bool(host) and not (
        (host == 'upcitemdb.com' or host.endswith('.upcitemdb.com'))
        and unquote(parsed.path).lower().startswith('/norob/'))



def select_product_images(candidate, upc_candidate=None, context=None):
    """Only use a gallery explicitly attached to the verified product page.

    UPC image arrays and Open Graph pictures are discovery hints, not identity
    evidence. Opaque filenames require a unique exact structured-variant binding
    corroborated by the full reference in raw page text, never a Vision guess.
    """
    selected = []
    context = context or {}
    page = candidate.get('url')
    if candidate.get('source') != 'UPCitemdb' and candidate.get('identity', {}).get('verified'):
        for image in candidate.get('image_evidence') or []:
            url = image.get('url')
            reference_key = 'manufacturer_item_number' if context.get('manufacturer_item_number') else 'vendor_item_number'
            exact_variant = (image.get('source') == 'product_variant_identifier'
                and reference_key in candidate.get('identity', {}).get('raw_identifier_matches', [])
                and variant_reference_matches(image.get('variant_identifiers'), context))
            filename_bound = image.get('source') == 'product_variant' and image_reference_matches(url, context)
            if ((exact_variant or filename_bound)
                    and image.get('source_page') == page
                    and url in (candidate.get('images') or [])
                    and product_image_url(url) and url not in selected
                    and not re.search(r'(?:^|[/_.-])on[-_]?model', unquote(urlsplit(url).path), re.I)):
                selected.append(url)
    offered = set(url for item in (candidate, upc_candidate or {})
                  for url in item.get('images') or [] if isinstance(url, str))
    return selected, len(offered - set(selected))


def clear_unsupported_stone_details(attributes, prefill=None):
    """A dark structural material does not establish a gemstone color or shape."""
    prefill = prefill or {}
    if not any(attributes.get(key) for key in (
            'center_stone_type', 'side_stone_1_type', 'side_stone_2_type')):
        for key in ('stone_primary_color', 'center_stone_shape',
                    'side_stone_1_shape', 'side_stone_2_shape'):
            if prefill.get(key) is None and key in attributes:
                attributes[key] = None
    return attributes


def image_reference_matches(url, context):
    """Require the supplied full item reference in the image basename.

    A product-page association alone does not establish the selected color/size.
    Opaque or style-only filenames are intentionally insufficient. No SKU suffix
    is guessed or removed. This is corroboration, not a visual identity guarantee.
    """
    references = [str(context.get(key) or '').strip() for key in
                  ('manufacturer_item_number', 'vendor_item_number')]
    references = [value for value in
                  (re.sub(r'[^a-z0-9]', '', value.lower()) for value in references) if value]
    if not references:
        return False
    filename = unquote(urlsplit(url).path).rsplit('/', 1)[-1].rsplit('.', 1)[0].lower()
    compact = re.sub(r'[^a-z0-9]', '', filename)
    # Prefer the manufacturer reference if present; never replace it with a
    # shorter vendor reference after a mismatch.
    reference = references[0]
    if not compact.startswith(reference):
        return False
    suffix = compact[len(reference):]
    return bool(re.fullmatch(r'(?:|(?:alt|detail|front|back|side|macro|clasp|overhead)\d*)', suffix))


def product_image_limit():
    """Use one proven product photo by default; opt in to up to three views."""
    import os
    try:
        return max(1, min(3, int(os.getenv('VISION_PRODUCT_IMAGE_LIMIT', '1'))))
    except ValueError:
        return 1


def variant_reference_matches(identifiers, context):
    """Exact complete reference only; a family model or GTIN alone is insufficient."""
    identifiers = identifiers if isinstance(identifiers, dict) else {}
    def compact(value):
        return re.sub(r'[^a-z0-9.:]', '', value.lower()) if isinstance(value, str) else ''
    wanted = compact(context.get('manufacturer_item_number') or context.get('vendor_item_number'))
    if not wanted or wanted not in [compact(identifiers.get(k)) for k in ('mpn', 'sku')]:
        return False
    expected_gtin, observed_gtin = compact(context.get('upc_code')), compact(identifiers.get('gtin'))
    return not (expected_gtin and observed_gtin and expected_gtin != observed_gtin)


def bind_product_gallery(product, page, context, raw_text):
    """Bind images to one exact structured variant, or the existing single gallery."""
    from service.product_identity import has_identifier
    product = product if isinstance(product, dict) else {}
    variants = product.get('variants') or []
    variants = variants if isinstance(variants, list) else []
    reference = context.get('manufacturer_item_number') or context.get('vendor_item_number')
    matches = [v for v in variants if isinstance(v, dict) and
               variant_reference_matches(v, context) and has_identifier(reference, raw_text)]
    source, selected = None, None
    if len(matches) == 1:
        source, selected = 'product_variant_identifier', matches[0]
    elif len(variants) == 1 and isinstance(variants[0], dict):
        # Retain the old filename-based route only without contradictory IDs.
        v = variants[0]
        stated = any(v.get(k) for k in ('sku', 'mpn'))
        if not stated or variant_reference_matches(v, context):
            source, selected = 'product_variant', v
    images, evidence = [], []
    if selected:
        values = selected.get('images') or []
        for image in values if isinstance(values, list) else []:
            value = image.get('url') if isinstance(image, dict) else image
            if product_image_url(value) and value not in images:
                images.append(value)
                evidence.append(dict(url=value, source=source, source_page=page,
                    variant_identifiers={k:selected.get(k) for k in ('sku','mpn','gtin')
                                         if isinstance(selected.get(k), str)}))
    return images, evidence, dict(variant_count=len(variants), exact_variant_count=len(matches),
        bound_image_count=len(images), binding=source or 'none')
