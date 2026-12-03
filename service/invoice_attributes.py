"""Conservative invoice-only rules. Never borrow web or brand-wide facts."""
import re


def invoice_category(line):
    text = str(line.get('description') or '').lower()
    if re.search(r'\b(ring|earring|necklace|pendant|enhancer)s?\b', text):
        return 'jewelry'
    supplied = str(line.get('category') or '').lower()
    if supplied in ('jewelry', 'watch'):
        return supplied
    # Millimetres alone are not evidence of a timepiece.
    return 'watch' if re.search(r'\b(watch|timepiece|movement|mvt)\b', text) else 'jewelry'


def attributes_from_invoice(line, vendor, fields, options, normalize, baseline=None):
    category = invoice_category(line)
    text = str(line.get('description') or '')
    upper = text.upper()
    attrs = {key: normalize(key, str((baseline or {})[key]), category)
             if (baseline or {}).get(key) is not None else None for key in fields}
    reasons = []

    def set_value(key, value):
        if key in attrs:
            attrs[key] = normalize(key, value, category)

    if line.get('sku_uncertain') is True:
        reasons.append('Product reference was marked uncertain by invoice recognition.')
    if not str(line.get('sku') or '').strip():
        reasons.append('Missing product reference.')
    if not text.strip():
        reasons.append('Missing product description.')

    if category == 'watch':
        attrs['watch_brand'] = None
        brand = str(line.get('brand') or '').strip()
        if not brand and str(vendor or '').strip().upper() not in ('SWATCH GROUP', 'THE SWATCH GROUP (U.S.) INC.'):
            brand = str(vendor or '').strip()
        if brand:
            set_value('watch_brand', brand)
        else:
            reasons.append('Watch manufacturer is missing; supplier group is not a watch brand.')
        diameter = re.search(r'\b(\d{2,3}(?:\.\d+)?)\s*MM\b', upper)
        if diameter:
            set_value('case_diameter', diameter[1])
        if re.search(r'\b(AUTO|AUTOMATIC|SELF[- ]WINDING)\b', upper):
            set_value('movement_type', 'Automatic')
        elif re.search(r'\bQUARTZ\b', upper):
            set_value('movement_type', 'Quartz')
        elif re.search(r'\b(MANUAL|HAND[- ]WINDING)\b', upper):
            set_value('movement_type', 'Manual')
        for color in ('Black', 'Blue', 'White', 'Green', 'Silver'):
            if re.search(r'\b' + color.upper() + r'\s+DIAL\b', upper):
                set_value('dial_color', color)
        # Do not translate compact manufacturer codes into guessed materials.
        return attrs, reasons

    # Recompute the affected fields from explicit invoice facts, preserving
    # other existing extraction behavior rather than dropping unrelated fields.
    for key in ('metal_type', 'metal_color', 'center_stone_type', 'center_stone_shape',
                'side_stone_1_type', 'side_stone_2_type', 'stone_primary_color'):
        if key in attrs:
            attrs[key] = None
    metal = None
    silver = bool(re.search(r'\b(SIL|SILVER|STERLING|S/S|925)\b', upper))
    karats = set(re.findall(r'\b(09|10|14|18|22|24)\s*K(?:T)?(?:[WYR])?\b', upper))
    if silver and len(karats) == 1 and next(iter(karats)) in ('14', '18'):
        metal = 'STSILVER/' + next(iter(karats)) + 'K'
    elif silver and not karats:
        metal = 'STSILVER'
    elif len(karats) == 1 and not silver:
        metal = next(iter(karats)) + 'K'
    elif len(karats) > 1:
        reasons.append('Multiple gold fineness values need review.')
    elif re.search(r'\b(STAINLESS STEEL|STEEL)\b', upper):
        metal = 'STSTEEL'
    elif re.search(r'\bPLATINUM\b', upper):
        metal = '950PL'
    elif re.search(r'\bCOBALT\b', upper):
        metal = 'Cobalt'
    if metal:
        set_value('metal_type', metal)

    # Fineness alone does not identify the color of gold.
    color_terms = {
        'White': r'\b(?:\d{2}\s*K(?:T)?W|WHITE GOLD)\b',
        'Yellow': r'\b(?:\d{2}\s*K(?:T)?Y|YELLOW GOLD)\b',
        'Rose': r'\b(?:\d{2}\s*K(?:T)?R|ROSE GOLD|PINK GOLD)\b',
    }
    colors = [color for color, pattern in color_terms.items() if re.search(pattern, upper)]
    if len(colors) == 1:
        set_value('metal_color', colors[0])
    elif silver and not karats:
        set_value('metal_color', 'White')

    product_patterns = (
        ('Earrings', r'\bEARRINGS?\b'), ('Bracelets', r'\b(BRACELET|BRCLT|BRCLTS|BRCL|BANGLE)S?\b'),
        ('Enhancers', r'\bENHANCERS?\b'), ('Necklaces', r'\b(NECKLACE|NCK|NEC|PENDANT)S?\b'),
        ('Wedding Bands', r'\bWEDDING\s+BANDS?\b'), ('Fashion Rings', r'\bRINGS?\b'),
        ('Chain', r'\bCHAINS?\b'),
    )
    for value, pattern in product_patterns:
        if re.search(pattern, upper):
            set_value('product_type', value)
            break

    unset = bool(re.search(r'\b(UNSET|MOUNTING|SEMIMOUNT|SEMI[- ]MOUNT)\b', upper))
    # These are substrate/material terms, even if they exist in a BC stone list.
    substrate = {'tantalum', 'titanium', 'zirconium', 'forged carbon', 'carbon fiber', 'enamel'}
    if not unset:
        stones = []
        for stone in options.get('center_stone_type', ()):
            if stone.lower() in substrate or stone.lower() in ('other', 'other gemstones', 'no stone'):
                continue
            pattern = r'(?<![A-Z0-9])' + re.escape(stone.upper()) + r'(?![A-Z0-9])'
            match = re.search(pattern, upper)
            if match:
                stones.append((match.start(), -len(stone), stone))
        if stones:
            set_value('center_stone_type', sorted(stones)[0][2])
        elif re.search(r'\bDI\b', upper):
            set_value('center_stone_type', 'Diamond')
        if attrs.get('center_stone_type'):
            for shape in ('Round', 'Oval', 'Cushion', 'Pear shape'):
                if re.search(r'\b' + re.escape(shape.upper()) + r'\b', upper):
                    set_value('center_stone_shape', shape)
                    break
    # Stone setting capacity in an unset mount is not a present center stone.
    if re.search(r'\bPOLISHED\b', upper):
        set_value('finishing_type', 'High Polish')
    if attrs.get('product_type') == 'Chain' and re.search(r'\bCURB\b', upper):
        set_value('chain_type', 'Curb')
    if re.search(r'\b(TITANIUM|ZIRCONIUM|TANTALUM|FORGED CARBON)\b', upper) and metal is None:
        reasons.append('Printed material has no supported jewelry metal_type mapping; left empty.')
    return attrs, reasons
