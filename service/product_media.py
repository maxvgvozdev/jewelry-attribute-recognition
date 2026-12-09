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



def select_product_images(candidate, upc_candidate=None):
    """Only use a gallery explicitly attached to the verified product page.

    UPC image arrays and Open Graph pictures are discovery hints, not identity
    evidence. An opaque image URL cannot be validated by the Vision model.
    """
    selected = []
    page = candidate.get('url')
    if candidate.get('source') != 'UPCitemdb' and candidate.get('identity', {}).get('verified'):
        for image in candidate.get('image_evidence') or []:
            url = image.get('url')
            if (image.get('source') == 'product_variant'
                    and image.get('source_page') == page
                    and url in (candidate.get('images') or [])
                    and product_image_url(url) and url not in selected):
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
