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
