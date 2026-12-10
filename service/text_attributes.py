"""Small explicit-text rules; preserve locked BC values and avoid new enum values."""
import re


def fill_explicit_jewelry_details(attributes, text, prefill=None):
    prefill = prefill or {}
    text = str(text or '')

    def choose(key, patterns):
        if prefill.get(key) is not None or key not in attributes:
            return
        found = []
        for value, pattern in patterns:
            match = re.search(pattern, text, re.I)
            if not match:
                continue
            prefix = text[max(0, match.start()-18):match.start()]
            if re.search(r'\b(?:no|not|without)\s+(?:an?\s+)?$', prefix, re.I):
                continue
            found.append(value)
        if len(set(found)) == 1:
            attributes[key] = found[0]

    choose('clasp_type', [(value, r'\b' + phrase + r'\s+clasp\b') for value, phrase in (
        ('Lobster', 'lobster'), ('Toggle', 'toggle'), ('Push', 'push'),
        ('Magnetic', 'magnetic'), ('Box', 'box'), ('Barrel', 'barrel'),
        ('Springring', 'spring[- ]ring'), ('Foldover', 'fold[- ]over'))])
    if attributes.get('product_type') in ('Chain', 'Necklaces', 'Bracelets'):
        # These names explicitly identify chain/link construction in the same
        # short clause. More than one type remains unresolved.
        choose('chain_type', [(value, r'\b' + re.escape(value) +
               r'\b(?:(?![.!?]).){0,65}\b(?:chain|links?)\b') for value in
               ('Cuban', 'Curb', 'Box', 'Cable', 'Rope', 'Figaro', 'Wheat', 'Rolo', 'Paper Clip')])
    choose('jewelry_shape', [(value, r'\b' + value +
           r'(?:[- ]shaped)?\s+(?:slide\s+)?(?:pendant|charm|earrings?|necklace)\b')
           for value in ('Heart', 'Cross', 'Star', 'Circle', 'Butterfly', 'Flower')])
    return attributes
