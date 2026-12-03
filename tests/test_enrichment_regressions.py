"""Offline regressions for the first cost benchmark findings."""
import ast
import json
import re
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest.mock import Mock

from service.product_identity import build_queries, make_context
from service.product_media import product_image_url, merchant_url
from scripts import firecrawl_proxy as proxy


class RegressionTests(unittest.TestCase):
    def attributes(self, text='', prefill=None, vision=None):
        tree = ast.parse(Path('service/api.py').read_text())
        env = dict(re=re, Optional=Optional, Dict=Dict, List=List, Any=Any,
                   _extract_json_from_text=json.loads)
        for node in tree.body:
            if isinstance(node, ast.AnnAssign) and getattr(node.target, 'id', '') in (
                    'VALID_BC365_OPTIONS', 'VALID_BC365_WATCH_OPTIONS'):
                env[node.target.id] = ast.literal_eval(node.value)
        functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in (
            '_normalize_to_bc365', '_build_attributes_from_text_and_vision')]
        exec(compile(ast.Module(body=functions, type_ignores=[]), 'attributes', 'exec'), env)
        return env['_build_attributes_from_text_and_vision']('Test', text, vision or [], 'SKU', prefill)

    def test_color_fills_with_prefilled_metal(self):
        attrs = self.attributes('18-karat yellow gold and forged carbon', {'metal_type': '18K'})
        self.assertEqual(attrs['metal_type'], '18K')
        self.assertEqual(attrs['metal_color'], 'Yellow')
        self.assertIsNone(attrs['center_stone_type'])
        self.assertIsNone(attrs['side_stone_1_type'])

    def test_explicit_values_stay_authoritative(self):
        attrs = self.attributes('18-karat yellow gold', {'metal_type': '18K', 'metal_color': 'White'})
        self.assertEqual(attrs['metal_color'], 'White')

    def test_no_gold_color_from_fineness(self):
        attrs = self.attributes('18k band')
        self.assertEqual(attrs['metal_type'], '18K')
        self.assertIsNone(attrs['metal_color'])

    def test_substrate_from_vision_is_not_stone(self):
        attrs = self.attributes(vision=[{'analysis': json.dumps({'center_stone_type': 'Forged carbon'})}])
        self.assertIsNone(attrs['center_stone_type'])

    def test_zirconium_does_not_match_zircon(self):
        self.assertIsNone(self.attributes('Zirconium ring')['center_stone_type'])
        self.assertEqual(self.attributes('Silver ring with Zircon')['center_stone_type'], 'Zircon')

    def test_query_deduplication_after_upc_model_insertion(self):
        context = make_context(brand='Brand', vendor_item_number='SKU', upc_code='123')
        context['upc_record'] = {'model': 'SKU', 'title': 'Ring'}
        queries = build_queries(context)
        self.assertEqual(len(queries), len(set(queries)))
        self.assertIn('Brand "SKU"', queries)
        self.assertTrue(any('Ring' in q for q in queries))

    def test_obvious_artwork_and_svg_filtered(self):
        for url in ('https://example.com/logo/alson_sig_250.svg',
                    'https://example.com/store-logo.jpg', 'https://example.com/image%2ESVG',
                    'https://example.com/banner/main.jpg'):
            self.assertFalse(product_image_url(url), url)
        self.assertTrue(product_image_url('https://example.com/products/SKU.jpg?v=1'))

    def test_only_upc_tracking_links_excluded(self):
        self.assertFalse(merchant_url('https://www.upcitemdb.com/norob/alink/?id=123'))
        self.assertTrue(merchant_url('https://merchant.example.com/item/123'))
        self.assertTrue(merchant_url('https://www.upcitemdb.com/upc/123'))

    def test_logo_filtered_before_og_fallback(self):
        meter = Mock()
        meter.post.return_value = {'data': {'product': {'variants': [{'images': [
            'https://example.com/store-logo.jpg', 'https://example.com/products/SKU.jpg']} ]},
            'metadata': {'og:image': 'https://example.com/logo.svg'}}}
        self.assertEqual(proxy.scrape('https://example.com/item', {}, meter=meter)['images'],
                         ['https://example.com/products/SKU.jpg'])

    def test_tracking_link_not_scraped(self):
        meter = Mock()
        with self.assertRaises(ValueError):
            proxy.scrape('https://www.upcitemdb.com/norob/alink/?id=123', {}, meter=meter)
        meter.post.assert_not_called()
