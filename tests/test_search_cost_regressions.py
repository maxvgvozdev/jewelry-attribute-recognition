import io
import json
import unittest
from unittest.mock import Mock, patch

from service.discovery_urls import candidate_url_key
from service.product_identity import check_candidate, make_context
from service.attribute_rules import clear_inapplicable_fields
from scripts import firecrawl_proxy as proxy
import test_enrichment_regressions


class SearchCostTests(unittest.TestCase):
    def test_tracking_parameters_do_not_change_key(self):
        self.assertEqual(candidate_url_key('https://shop.test/page?path=/products/SKU&srsltid=aaa&utm_source=x'),
                         candidate_url_key('https://shop.test/page?path=/products/SKU&srsltid=bbb'))

    def test_product_query_parameters_and_variants_preserved(self):
        for parameter in ('path', 'variant', 'sku', 'size'):
            self.assertNotEqual(candidate_url_key('https://shop.test/page?' + parameter + '=A'),
                                candidate_url_key('https://shop.test/page?' + parameter + '=B'))

    def test_hash_product_routes_preserved(self):
        self.assertNotEqual(candidate_url_key('https://shop.test/page#!/products/A'),
                            candidate_url_key('https://shop.test/page#!/products/B'))

    def test_dedupe_happens_before_paid_scrape_and_keeps_original_url(self):
        a = 'https://shop.test/page?path=/products/SKU&srsltid=aaa'
        b = 'https://shop.test/page?path=/products/SKU&srsltid=bbb'
        c = 'https://shop.test/page?path=/products/OTHER'
        meter = Mock()
        meter.post.return_value = {'data': {'web': [{'url': x} for x in (a,b,c)]}}
        decision = {'verified': False, 'brand_confirmed': False,
                    'reason_codes': ['brand_not_in_page'], 'conflicts': []}
        with patch.object(proxy.sys, 'argv', ['proxy', 'search', 'Test SKU', '--context']), \
             patch.object(proxy.sys, 'stdin', io.StringIO('{}')), \
             patch.dict(proxy.os.environ, {'FIRECRAWL_API_KEY': 'secret'}), \
             patch.object(proxy, 'Meter', return_value=meter), \
             patch.object(proxy, 'build_queries', return_value=['query']), \
             patch.object(proxy, 'scrape', return_value={}) as scrape, \
             patch.object(proxy, 'check_candidate', return_value=decision), \
             patch('sys.stdout', io.StringIO()):
            proxy.main()
        self.assertEqual([call.args[0] for call in scrape.call_args_list], [a,c])
        events = [call for call in meter.event.call_args_list if call.args[0] == 'candidate']
        self.assertEqual(events[0].kwargs['reason_codes'], ['brand_not_in_page'])

    def test_reason_distinguishes_raw_vs_extracted_identifier(self):
        context = make_context(brand='Test Brand', vendor_item_number='SKU123')
        item = {'verification_text': 'Test Brand SKU123', 'identifiers': {'sku': 'OTHER'}}
        result = check_candidate(context, item)
        self.assertFalse(result['verified'])
        self.assertIn('identifier_not_in_product_data', result['reason_codes'])
        self.assertEqual(result['raw_identifier_matches'], ['vendor_item_number'])
        item['identifiers'] = {'sku': 'SKU123'}
        item['verification_text'] = 'Test Brand'
        result = check_candidate(context, item)
        self.assertIn('identifier_not_in_raw_page', result['reason_codes'])

    def test_brand_and_conflict_reasons_retained(self):
        context = make_context(brand='Brand', vendor_item_number='SKU', attributes={'product_type': 'Bracelets'})
        result = check_candidate(context, {'verification_text': 'Other SKU', 'identifiers': {'sku': 'SKU'},
                                           'product_title': 'Necklace'})
        self.assertIn('brand_not_in_page', result['reason_codes'])
        self.assertIn('context_conflict', result['reason_codes'])
        self.assertTrue(result['conflicts'])


class CategoryTests(unittest.TestCase):
    def attrs(self, *args, **kwargs):
        return test_enrichment_regressions.RegressionTests().attributes(*args, **kwargs)

    def test_pave_alone_does_not_establish_second_stone(self):
        for word in ('Pavé-set', 'Pave-set', 'Halo'):
            attrs = self.attrs('Sterling silver bracelet with ' + word + ' diamonds', {'product_type': 'Bracelets'})
            self.assertEqual(attrs['center_stone_type'], 'Diamond')
            self.assertIsNone(attrs['side_stone_1_type'])
            self.assertIsNone(attrs['wedding_band_setting_type'])

    def test_wedding_band_pave_still_supported(self):
        attrs = self.attrs('Wedding band with pavé-set diamonds', {'product_type': 'Wedding Bands'})
        self.assertEqual(attrs['wedding_band_setting_type'], 'Pave')

    def test_explicit_side_diamonds_can_coexist_with_center_diamond(self):
        attrs = self.attrs('Ring with center diamond and side diamonds', {'product_type': 'Fashion Rings'})
        self.assertEqual(attrs['side_stone_1_type'], 'Diamond')

    def test_bc_side_stone_value_is_not_cleared(self):
        attrs = self.attrs('Bracelet pavé diamonds', {'product_type': 'Bracelets', 'side_stone_1_type': 'Diamond'})
        self.assertEqual(attrs['side_stone_1_type'], 'Diamond')

    def test_category_scrub_covers_vision_values_and_preserves_bc(self):
        attrs = {'product_type': 'Bracelets', 'wedding_band_setting_type': 'Pave',
                 'necklace_type': 'Pendant', 'bracelet_type': 'Bangle'}
        result = clear_inapplicable_fields(attrs)
        self.assertIsNone(result['wedding_band_setting_type'])
        self.assertIsNone(result['necklace_type'])
        self.assertEqual(result['bracelet_type'], 'Bangle')
        result = clear_inapplicable_fields({'product_type': 'Bracelets', 'wedding_band_setting_type': 'Pave'},
                                          {'wedding_band_setting_type': 'Pave'})
        self.assertEqual(result['wedding_band_setting_type'], 'Pave')
