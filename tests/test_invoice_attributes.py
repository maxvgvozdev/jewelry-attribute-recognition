import ast
import re
import unittest
from pathlib import Path
from typing import Any, Optional
from service.invoice_attributes import attributes_from_invoice, invoice_category

TREE = ast.parse(Path('service/api.py').read_text())
OPTIONS = {}
for node in TREE.body:
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id in ('VALID_BC365_OPTIONS', 'VALID_BC365_WATCH_OPTIONS'):
        OPTIONS[node.target.id] = ast.literal_eval(node.value)
ENV = dict(OPTIONS, Any=Any, Optional=Optional)
FN = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == '_normalize_to_bc365')
exec(compile(ast.Module(body=[FN], type_ignores=[]), 'normalization', 'exec'), ENV)
FIELDS = {node.name: [n.target.id for n in node.body if isinstance(n, ast.AnnAssign)]
          for node in TREE.body if isinstance(node, ast.ClassDef) and node.name in ('JewelryAttributes', 'WatchAttributes')}


class InvoiceAttributeTests(unittest.TestCase):
    def parse(self, text, category='jewelry', brand='Test Brand', vendor='Test Supplier', **extra):
        line=dict(description=text, sku='TEST-123', category=category, brand=brand, **extra)
        fields=FIELDS['WatchAttributes' if invoice_category(line)=='watch' else 'JewelryAttributes']
        return attributes_from_invoice(line,vendor,fields,OPTIONS['VALID_BC365_OPTIONS'],ENV['_normalize_to_bc365'])

    def test_stuller_white_gold_and_unset_mount(self):
        a,_=self.parse('14KW; Unset; Round; 6.5mm :: 1 CT; Cocktail-Style Earring Mounting; Rhodium-Plated')
        self.assertEqual(a['metal_type'],'14K')
        self.assertEqual(a['metal_color'],'White')
        self.assertEqual(a['product_type'],'Earrings')
        self.assertIsNone(a['center_stone_type'])
        self.assertIsNone(a['center_stone_shape'])

    def test_mixed_metals(self):
        for desc,metal in [('RING DI SIL/18K','STSILVER/18K'),('RING IB SIL/14K','STSILVER/14K')]:
            a,_=self.parse(desc)
            self.assertEqual(a['metal_type'],metal)
            self.assertIsNone(a['metal_color'])

    def test_silver_and_diamond_abbreviations(self):
        a,_=self.parse('9.5MM ARMORY LINK BRACELET DI SIL')
        self.assertEqual(a['metal_type'],'STSILVER')
        self.assertEqual(a['center_stone_type'],'Diamond')

    def test_gold_does_not_imply_yellow(self):
        a,_=self.parse('18K ENHANCER')
        self.assertEqual(a['metal_type'],'18K')
        self.assertIsNone(a['metal_color'])

    def test_materials_are_not_gemstones(self):
        for material in ('Tantalum','Zirconium','Titanium','Forged carbon'):
            a,reason=self.parse(material+' band')
            self.assertIsNone(a['center_stone_type'],material)
            self.assertIsNone(a['metal_type'],material)
            self.assertTrue(reason)

    def test_actual_zircon_gemstone_still_allowed(self):
        a,_=self.parse('Silver ring with Zircon')
        self.assertEqual(a['center_stone_type'],'Zircon')

    def test_longines_item_brand_beats_supplier_group(self):
        a,_=self.parse('LNG ULTCRHN 43MM CRBTTN BLKST AUTO',category='watch',brand='Longines',vendor='SWATCH GROUP')
        self.assertEqual(a['watch_brand'],'Longines')
        self.assertEqual(a['movement_type'],'Automatic')
        self.assertEqual(a['case_diameter'],'43')

    def test_missing_brand_does_not_become_swatch(self):
        a,reason=self.parse('43MM AUTO',category='watch',brand='',vendor='SWATCH GROUP')
        self.assertIsNone(a['watch_brand'])
        self.assertTrue(reason)

    def test_invoice_abbreviated_type(self):
        a,_=self.parse('S/S Anthem Curb 8mm Link Brclt SZ 7.5')
        self.assertEqual(a['metal_type'],'STSILVER')
        self.assertEqual(a['product_type'],'Bracelets')
        a,_=self.parse('THOROUGHBRED LARIAT CHN NCK DI')
        self.assertEqual(a['product_type'],'Necklaces')

    def test_mm_does_not_choose_watch_category(self):
        self.assertEqual(invoice_category({'description':'5.5mm Mercer ring'}),'jewelry')

    def test_uncertain_sku_is_flagged_not_rewritten(self):
        _,reason=self.parse('RING',sku_uncertain=True)
        self.assertTrue(reason)

    def test_only_existing_attribute_fields(self):
        a,_=self.parse('14KW ring with Blue Sapphire')
        self.assertEqual(set(a),set(FIELDS['JewelryAttributes']))
        self.assertEqual(a['center_stone_type'],'Blue Sapphire')

    def test_unrelated_baseline_fields_are_preserved(self):
        fields=FIELDS['WatchAttributes']
        a,_=attributes_from_invoice(dict(sku='TEST',brand='Longines',category='watch',description='43MM AUTO'),
            'SWATCH GROUP',fields,OPTIONS['VALID_BC365_OPTIONS'],ENV['_normalize_to_bc365'],
            baseline={'water_resistance_m':'100','case_material':'Titanium','watch_brand':'SWATCH GROUP'})
        self.assertEqual(a['water_resistance_m'],'100')
        self.assertEqual(a['case_material'],'Titanium')
        self.assertEqual(a['watch_brand'],'Longines')


if __name__=='__main__':unittest.main()
