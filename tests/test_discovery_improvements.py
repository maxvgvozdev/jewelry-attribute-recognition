import unittest
from service.product_identity import make_context, build_queries, check_candidate, has_identifier
from service.reference_search import model_and_size, size_confirmed
from service.text_attributes import fill_explicit_jewelry_details
from service.attribute_rules import exclude_unbundled_chain


class DiscoveryImprovements(unittest.TestCase):
    def context(self, brand='Lashbrook', reference='AB8HB-10.25'):
        return make_context(brand=brand, vendor_item_number=reference)

    def page(self, size='10.25', raw='Lashbrook AB8HB. Ring Size: 10.25'):
        return dict(product_title='Band', verification_text=raw, product_size=size,
                    identifiers={'sku': 'AB8HB'}, description='Cobalt band')

    def test_lashbrook_base_route_inside_four_query_budget(self):
        queries=build_queries(self.context())[:4]
        self.assertIn('Lashbrook "AB8HB-10.25"', queries)
        self.assertIn('Lashbrook "AB8HB"', queries)

    def test_model_plus_selected_size_can_confirm(self):
        result=check_candidate(self.context(), self.page())
        self.assertTrue(result['verified'])
        self.assertEqual(result['verification_method'], 'base_model_and_explicit_size')
        self.assertEqual(result['reason_codes'], [])
        self.assertTrue(result['warnings'])

    def test_base_only_wrong_or_ambiguous_size_never_confirms(self):
        for page in (self.page(size=None), self.page(size='12'),
                     self.page(raw='Lashbrook AB8HB sizes: 10.25 12'),
                     self.page(raw='Lashbrook AB8HB size: 10.25 12'),
                     self.page(raw='Lashbrook AB8HB Ring Size: 10.25. Ring Size: 12')):
            result=check_candidate(self.context(),page)
            self.assertFalse(result['verified'])
            self.assertIn('base_model_found_but_size_unconfirmed',result['reason_codes'])

    def test_wrong_brand_and_different_model_still_fail(self):
        self.assertFalse(check_candidate(self.context(),self.page(raw='Other AB8HB Ring Size: 10.25'))['verified'])
        page=self.page();page['identifiers']={'sku':'AB8HC'}
        self.assertFalse(check_candidate(self.context(),page)['verified'])

    def test_full_sku_does_not_hide_contradictory_size(self):
        page=self.page(size='12',raw='Lashbrook AB8HB-10.25 Ring Size: 12')
        page['identifiers']={'sku':'AB8HB-10.25'}
        result=check_candidate(self.context(),page)
        self.assertFalse(result['verified'])
        self.assertIn('context_conflict',result['reason_codes'])

    def test_lagos_size_route_and_no_generic_suffix_stripping(self):
        self.assertEqual(model_and_size(self.context('LAGOS','05-12345-7.5')),('05-12345','7.5'))
        self.assertEqual(model_and_size(self.context('Other','AB8HB-10.25')),('',''))
        self.assertEqual(model_and_size(self.context('Lashbrook','AB8HB-BLUE')),('',''))

    def test_exact_colon_decimal_identifiers_and_substrings(self):
        self.assertTrue(has_identifier('12345:100067:S','Style #: 12345:100067:S'))
        self.assertTrue(has_identifier('AB8HB-10.25','Lashbrook AB8HB-10.25'))
        self.assertFalse(has_identifier('AB8HB-10.25','Lashbrook AB8HB-102.5'))
        self.assertFalse(has_identifier('12345','991234599'))

    def test_supplier_free_query_does_not_bypass_brand_gate(self):
        c=self.context('Quality Gold','ABC123-24');c['attributes']={'product_type':'Chain'}
        self.assertIn('"ABC123-24" Chain',build_queries(c)[:4])
        self.assertFalse(check_candidate(c,{'verification_text':'Other ABC123-24',
            'identifiers':{'sku':'ABC123-24'},'description':'14K chain'})['verified'])

    def test_bare_number_is_not_size_evidence(self):
        self.assertFalse(size_confirmed('10.25 Cobalt','10.25','10.25'))
        self.assertFalse(size_confirmed('Ring Size: 10.25','10.25','1.025'))


class ExplicitDetails(unittest.TestCase):
    def attrs(self):
        return dict(product_type='Chain',clasp_type=None,chain_type=None,jewelry_shape=None)

    def test_chain_and_clasp_without_vision(self):
        a=fill_explicit_jewelry_details(self.attrs(),'14K 24 inch flat Cuban with Lobster Clasp Chain')
        self.assertEqual(a['clasp_type'],'Lobster')
        self.assertEqual(a['chain_type'],'Cuban')

    def test_explicit_prefill_and_ambiguous_clasps(self):
        a=self.attrs();a['clasp_type']='Toggle'
        fill_explicit_jewelry_details(a,'Cuban chain with Lobster clasp',{'clasp_type':'Toggle'})
        self.assertEqual(a['clasp_type'],'Toggle')
        a=fill_explicit_jewelry_details(self.attrs(),'Lobster clasp or Toggle clasp')
        self.assertIsNone(a['clasp_type'])

    def test_shape_and_word_boundaries(self):
        a=fill_explicit_jewelry_details(self.attrs(),'Polished Heart Slide Pendant')
        self.assertEqual(a['jewelry_shape'],'Heart')
        a=fill_explicit_jewelry_details(self.attrs(),'Heartfelt gift for someone, without a lobster clasp')
        self.assertIsNone(a['clasp_type']);self.assertIsNone(a['jewelry_shape'])

    def test_unbundled_chain_rule_still_wins(self):
        a=self.attrs();a['product_type']='Necklaces'
        text='Pendant only; chain not included. Add a box chain with Lobster clasp.'
        a=fill_explicit_jewelry_details(a,text)
        a=exclude_unbundled_chain(a,text)
        self.assertIsNone(a['chain_type']);self.assertIsNone(a['clasp_type'])


class ImageBudget(unittest.TestCase):
    def test_default_one_and_explicit_three(self):
        from unittest.mock import patch
        from service.product_media import product_image_limit
        with patch.dict('os.environ', {}, clear=True):
            self.assertEqual(product_image_limit(),1)
        for value, expected in [('3',3),('99',3),('0',1),('invalid',1)]:
            with patch.dict('os.environ', {'VISION_PRODUCT_IMAGE_LIMIT':value}):
                self.assertEqual(product_image_limit(),expected)
