import unittest
import test_enrichment_regressions
from service.product_media import image_reference_matches, select_product_images
from service.attribute_rules import exclude_unbundled_chain, unassigned_stone_notes


class VariantAndBundleTests(unittest.TestCase):
    def attrs(self, *args, **kwargs):
        return test_enrichment_regressions.RegressionTests().attributes(*args, **kwargs)

    def test_color_variant_is_not_style_family(self):
        context = {'vendor_item_number': 'P12345ABLU'}
        self.assertFalse(image_reference_matches('https://cdn.test/P12345-ARED.jpg', context))
        self.assertFalse(image_reference_matches('https://cdn.test/P12345.jpg', context))
        self.assertTrue(image_reference_matches('https://cdn.test/P12345-ABLU-alt1.jpg', context))

    def test_opaque_model_and_extra_size_suffix_rejected(self):
        context = {'vendor_item_number': 'SKU10'}
        for url in ('opaque.jpg', 'SKU10-onmodel1.jpg', 'SKU100.jpg'):
            self.assertFalse(image_reference_matches('https://cdn.test/' + url, context))
        self.assertTrue(image_reference_matches('https://cdn.test/SKU10.jpg', context))
        self.assertFalse(image_reference_matches('https://cdn.test/SKU10.jpg', {}))

    def test_manufacturer_reference_precedes_shorter_vendor_code(self):
        self.assertFalse(image_reference_matches('https://cdn.test/SHORT.jpg',
            {'manufacturer_item_number': 'FULL123BLUE', 'vendor_item_number': 'SHORT'}))

    def test_provenance_cannot_bypass_variant_check(self):
        url = 'https://cdn.test/P12345-ARED.jpg'
        page = {'url': 'https://shop.test/product?color=BLUE', 'identity': {'verified': True},
                'images': [url], 'image_evidence': [{'url': url, 'source': 'product_variant',
                                                  'source_page': 'https://shop.test/product?color=BLUE'}]}
        self.assertEqual(select_product_images(page, context={'vendor_item_number': 'P12345ABLU'}), ([], 1))

    def test_mixed_metals_and_spelling_variants(self):
        for fineness in ('14K', '14-karat', '14 kt', '18K', '18-karat'):
            result = self.attrs('Necklace in sterling silver with ' + fineness + ' yellow gold',
                                {'product_type': 'Necklaces'})
            self.assertEqual(result['metal_type'], 'STSILVER/' + fineness[:2] + 'K')

    def test_explicit_bc_metal_stays_authoritative(self):
        result = self.attrs('Sterling silver with 14-karat yellow gold', {'metal_type': 'STSILVER'})
        self.assertEqual(result['metal_type'], 'STSILVER')

    def test_plain_silver_and_gold_not_changed_to_mixture(self):
        self.assertEqual(self.attrs('Sterling silver bracelet')['metal_type'], 'STSILVER')
        self.assertEqual(self.attrs('18-karat yellow gold pendant')['metal_type'], '18K')

    def test_excluded_chain_clears_vision_inferences(self):
        for text in ('Amulet only; chain not included. Add a box chain.',
                     'Pendant only. Chain sold separately.', 'Pendant without a chain.'):
            result = exclude_unbundled_chain({'product_type': 'Enhancers', 'chain_type': 'Box',
                                              'clasp_type': 'Lobster'}, text)
            self.assertIsNone(result['chain_type'])
            self.assertIsNone(result['clasp_type'])

    def test_bc_chain_details_preserved_and_included_chain_untouched(self):
        result = exclude_unbundled_chain({'product_type': 'Enhancers', 'chain_type': 'Box',
                                          'clasp_type': 'Lobster'}, 'Chain not included',
                                         {'chain_type': 'Box', 'clasp_type': 'Lobster'})
        self.assertEqual(result['clasp_type'], 'Lobster')
        result = exclude_unbundled_chain({'product_type': 'Necklaces', 'chain_type': 'Box'},
                                         'Pendant with included box chain')
        self.assertEqual(result['chain_type'], 'Box')

    def test_unassigned_onyx_remains_note_not_guessed_role(self):
        attrs = self.attrs('Green onyx, pavé-set diamonds', {'center_stone_type': 'Diamond'})
        self.assertEqual(attrs['center_stone_type'], 'Diamond')
        self.assertIsNone(attrs['side_stone_1_type'])
        notes = unassigned_stone_notes('Green onyx, pavé-set diamonds', attrs,
                                      ['Diamond', 'Green onyx', 'Onyx'])
        self.assertEqual(len(notes), 1)
        self.assertIn('green onyx', notes[0])

    def test_named_blue_stone_color_does_not_become_gold_color(self):
        attrs = self.attrs('18-karat yellow gold, Sky blue topaz', {'metal_type': '18K'})
        self.assertEqual(attrs['metal_color'], 'Yellow')
        self.assertEqual(attrs['stone_primary_color'], 'Blue')

    def test_explicit_bc_stone_color_is_retained(self):
        attrs = self.attrs('Blue Topaz pendant', {'stone_primary_color': 'White'})
        self.assertEqual(attrs['stone_primary_color'], 'White')
