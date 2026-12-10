import unittest
from service.product_media import select_product_images, clear_unsupported_stone_details


class MediaIdentityTests(unittest.TestCase):
    def page(self):
        return {'url': 'https://merchant.test/item', 'identity': {'verified': True},
                'images': ['https://cdn.test/exact.jpg'],
                'image_evidence': [{'url': 'https://cdn.test/exact.jpg',
                                    'source': 'product_variant',
                                    'source_page': 'https://merchant.test/item'}]}

    def test_upc_brand_and_barcode_do_not_verify_gallery(self):
        record = {'source': 'UPCitemdb', 'identity': {'verified': True},
                  'images': ['https://cdn.test/opaque.jpeg',
                             'https://cdn.test/14k_6.5mm_size_5.5.jpg']}
        self.assertEqual(select_product_images(record), ([], 2))

    def test_only_bound_gallery_reaches_model(self):
        page = self.page()
        unrelated = 'https://cdn.test/unrelated.jpg'
        page['images'].append(unrelated)
        self.assertEqual(select_product_images(page, context={'vendor_item_number': 'exact'}), (['https://cdn.test/exact.jpg'], 1))

    def test_upc_only_extras_not_added_to_verified_gallery(self):
        self.assertEqual(select_product_images(self.page(), {'images': ['https://cdn.test/wrong.jpg']}, {'vendor_item_number': 'exact'}),
                         (['https://cdn.test/exact.jpg'], 1))

    def test_unverified_page_cannot_bind_gallery(self):
        page = self.page()
        page['identity']['verified'] = False
        self.assertEqual(select_product_images(page, context={'vendor_item_number': 'exact'}), ([], 1))

    def test_wrong_source_page_rejected(self):
        page = self.page()
        page['image_evidence'][0]['source_page'] = 'https://merchant.test/other'
        self.assertEqual(select_product_images(page, context={'vendor_item_number': 'exact'}), ([], 1))

    def test_og_image_and_identifier_in_filename_are_insufficient(self):
        page = self.page()
        page['image_evidence'][0]['source'] = 'open_graph'
        self.assertEqual(select_product_images(page, context={'vendor_item_number': 'exact'}), ([], 1))

    def test_structural_black_not_gemstone_color(self):
        result = clear_unsupported_stone_details({'center_stone_type': None,
            'stone_primary_color': 'Black', 'center_stone_shape': 'Round'})
        self.assertIsNone(result['stone_primary_color'])
        self.assertIsNone(result['center_stone_shape'])

    def test_existing_bc_details_preserved(self):
        result = clear_unsupported_stone_details({'stone_primary_color': 'Black'},
                                                {'stone_primary_color': 'Black'})
        self.assertEqual(result['stone_primary_color'], 'Black')

    def test_real_gemstone_details_retained(self):
        result = clear_unsupported_stone_details({'center_stone_type': 'Diamond',
                                                'stone_primary_color': 'White'})
        self.assertEqual(result['stone_primary_color'], 'White')
