"""Small explicit-text rules; preserve locked BC values and avoid new enum values."""
import re


def fill_explicit_jewelry_details(attributes, text, prefill=None, stone_options=()):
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
        # Require a construction label or the common 'Cuban with Lobster
        # Clasp Chain' title form. Metaphors such as Cable-like S-curves
        # do not identify another chain construction.
        choose('chain_type', [(value, r'\b' + re.escape(value) +
               r'\s+(?:(?:chain|links?)\b|with\s+(?:[a-z-]+\s+){0,3}clasp\s+chain\b)') for value in
               ('Cuban', 'Curb', 'Box', 'Cable', 'Rope', 'Figaro', 'Wheat', 'Rolo', 'Paper Clip')])
    choose('jewelry_shape', [(value, r'\b' + value +
           r'(?:[- ]shaped)?\s+(?:slide\s+)?(?:pendant|charm|earrings?|necklace)\b')
           for value in ('Heart', 'Cross', 'Star', 'Circle', 'Butterfly', 'Flower')])

    # A product's cushion outline is not proof of a cushion-cut gemstone.
    # Require an established named gemstone in the text and no other distinct
    # gemstone mention before assigning an unqualified cut to the center field.
    primary = str(attributes.get('center_stone_type') or '').lower()
    distinct = []
    for stone in stone_options:
        name = stone.lower()
        if name in ('other gemstones', 'no stone', 'enamel', 'glass', 'resin (plastic)',
                    'forged carbon', 'carbon fiber', 'tantalum', 'titanium', 'zirconium'):
            continue
        if re.search(r'(?<![a-z0-9])' + re.escape(name) + r's?(?![a-z0-9])', text.lower()):
            if primary and name not in primary and primary not in name:
                distinct.append(name)
    if primary and primary in text.lower() and not distinct:
        choose('center_stone_shape', [(value, r'\b' + phrase + r'[- ]+cut\b') for value, phrase in (
            ('Cushion', 'cushion'), ('Round', 'round'), ('Oval', 'oval'),
            ('Emerald', 'emerald'), ('Princess', 'princess'), ('Pear shape', 'pear'),
            ('Heart shape', 'heart'), ('Marquise', 'marquise'), ('Asscher', 'asscher'),
            ('Radiant', 'radiant'), ('Baguette', 'baguette'))])
    choose('finishing_type', [('High Polish', r'\b(?:high[- ]polish|polished\s+finish)\b'),
                             ('Satin', r'\bsatin\s+finish\b'),
                             ('Brushed', r'\bbrushed\s+finish\b')])
    return attributes
