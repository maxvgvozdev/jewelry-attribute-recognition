"""Deduplication keys only: retain product query parameters and hash routes."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING = {'srsltid', 'gclid', 'dclid', 'fbclid', 'msclkid', 'gbraid', 'wbraid'}


def candidate_url_key(url):
    parsed = urlsplit(url)
    query = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
             if key.lower() not in TRACKING and not key.lower().startswith('utm_')]
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path,
                       urlencode(query), parsed.fragment))
