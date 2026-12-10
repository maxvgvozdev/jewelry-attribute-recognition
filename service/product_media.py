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
    evidence. An opaque image URL cannot be validated by the Vision model.
    """
    selected = []
    context = context or {}
    page = candidate.get('url')
    if candidate.get('source') != 'UPCitemdb' and candidate.get('identity', {}).get('verified'):
        for image in candidate.get('image_evidence') or []:
            url = image.get('url')
            if (image.get('source') == 'product_variant'
                    and image.get('source_page') == page
                    and url in (candidate.get('images') or [])
                    and product_image_url(url) and url not in selected
                    and image_reference_matches(url, context)):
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
