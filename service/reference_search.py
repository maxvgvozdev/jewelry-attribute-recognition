"""Brand-specific discovery hints, never substitutes for exact variant evidence."""
import re
from decimal import Decimal, InvalidOperation


def model_and_size(context):
    reference = str(context.get('manufacturer_item_number') or context.get('vendor_item_number') or '').strip()
    brand = str(context.get('brand') or '').strip().lower()
    pattern = None
    if brand in ('lashbrook', 'lashbrook designs'):
        pattern = r'([a-z][a-z0-9/()]*)-(\d{1,2}(?:\.\d{1,2})?)'
    elif brand == 'lagos':
        pattern = r'(\d{2}-\d{5})-(\d{1,2}(?:\.\d{1,2})?)'
    match = re.fullmatch(pattern, reference, re.I) if pattern else None
    if match and Decimal('0') < Decimal(match[2]) < Decimal('40'):
        return match[1], match[2]
    return '', ''


def size_confirmed(raw_text, extracted, expected):
    def number(value):
        value = str(value or '').strip()
        if not re.fullmatch(r'\d{1,2}(?:\.\d{1,2})?', value):
            return None
        try:
            return Decimal(value)
        except InvalidOperation:
            return None
    wanted = number(expected)
    if wanted is None or number(extracted) != wanted:
        return False
    # Dropdown entries or a bare number are not proof of the selected variant.
    found = re.findall(r'\b(?:ring\s+size|size)\s*[:|]?\s*(\d{1,2}(?:\.\d{1,2})?)(?![\d.])(?=[ \t]*(?:\||\r?\n|$))',
                       raw_text, re.I)
    return bool(found) and {number(value) for value in found} == {wanted}


def fallback_queries(context):
    brand = str(context.get('brand') or '').strip()
    model, size = model_and_size(context)
    queries = [brand + ' "' + model + '" "' + size + '"',
               brand + ' "' + model + '"'] if model else []
    reference = str(context.get('vendor_item_number') or '').strip().replace('"', '')
    if brand.lower() == 'stuller' and ':' in reference:
        queries.append(brand + ' "' + reference.split(':')[0] + '" earrings')
    if reference and brand.lower() in ('quality gold', 'stuller'):
        # Supplier names may be absent on retail pages. This affects discovery,
        # not the independent brand/identity acceptance check.
        product = str((context.get('attributes') or {}).get('product_type') or 'jewelry')
        queries.append('"' + reference + '" ' + product)
    return queries


def size_conflicts(extracted, expected):
    pattern = r'\d{1,2}(?:\.\d{1,2})?'
    actual = str(extracted or '').strip()
    target = str(expected or '').strip()
    return bool(re.fullmatch(pattern, actual) and re.fullmatch(pattern, target)
                and Decimal(actual) != Decimal(target))
