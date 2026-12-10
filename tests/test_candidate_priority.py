import io
import json
import unittest
from unittest.mock import Mock, patch

from scripts import firecrawl_proxy as proxy
from service.candidate_priority import discovery_priority, stop_broad_size_candidates
from service.product_identity import make_context
from service.text_attributes import fill_explicit_jewelry_details


class CandidatePriorityTests(unittest.TestCase):
    def context(self):
        return make_context(brand='Lashbrook',vendor_item_number='AB7B-10.25')

    def test_specific_variant_before_base_before_other_models(self):
        c=self.context()
        exact=discovery_priority(c,'https://shop.test/ab7b-10.25')
        split=discovery_priority(c,'https://shop.test/item',{'title':'Lashbrook AB7B, size 10.25'})
        base=discovery_priority(c,'https://shop.test/ab7b/')
        wrong=discovery_priority(c,'https://shop.test/nab7b/')
        self.assertLess(exact,split);self.assertLess(split,base);self.assertLess(base,wrong)

    def test_tracking_tokens_do_not_provide_match(self):
        self.assertEqual(discovery_priority(self.context(),'https://shop.test/item?srsltid=AB7B-10.25')[0],3)

    def test_budget_cannot_be_bypassed_by_search_hints(self):
        self.assertFalse(stop_broad_size_candidates(1,(3,1)))
        self.assertTrue(stop_broad_size_candidates(2,(2,0)))
        self.assertTrue(stop_broad_size_candidates(2,(0,1)))
        self.assertTrue(stop_broad_size_candidates(2,(1,1)))

    def run_proxy(self, results, pages):
        c=self.context();meter=Mock()
        meter.post.return_value={'data':{'web':results}}
        with patch.object(proxy.sys,'argv',['proxy','search','Lashbrook AB7B-10.25','--context']), \
             patch.object(proxy.sys,'stdin',io.StringIO(json.dumps(c))), \
             patch.dict(proxy.os.environ,{'FIRECRAWL_API_KEY':'secret'}), \
             patch.object(proxy,'Meter',return_value=meter), \
             patch.object(proxy,'build_queries',return_value=['query']), \
             patch.object(proxy,'scrape',side_effect=lambda url,*a,**k: dict(pages[url])) as scrape, \
             patch('sys.stdout',io.StringIO()) as stdout:
            proxy.main()
            return scrape.call_args_list,meter.event.call_args_list,json.loads(stdout.getvalue())

    def page(self, size='10'):
        return {'verification_text':'Lashbrook AB7B\nRing Size: '+size,
                'product_size':size,'identifiers':{'sku':'AB7B'},'product_title':'Band'}

    def test_broad_pages_stop_after_two_proven_size_conflicts(self):
        urls=['https://shop.test/a','https://shop.test/b','https://shop.test/c','https://shop.test/d']
        results=[{'url':u,'title':'Lashbrook AB7B sizes 10 10.25 11'} for u in urls]
        calls,events,result=self.run_proxy(results,{u:self.page() for u in urls})
        self.assertEqual(len(calls),2)
        self.assertFalse(result['data'])
        self.assertEqual(sum(call.kwargs.get('reason')=='repeated_wrong_size_budget' for call in events),2)

    def test_specific_hint_is_checked_before_bad_broad_pages(self):
        broad='https://shop.test/ab7b/'
        exact='https://shop.test/matching'
        results=[{'url':broad},{'url':exact,'description':'Lashbrook AB7B Size: 10.25'}]
        calls,_,result=self.run_proxy(results,{broad:self.page(),exact:self.page('10.25')})
        self.assertEqual(calls[0].args[0],exact)
        self.assertEqual(len(calls),1)
        self.assertTrue(result['data'][0]['identity']['verified'])


class TextShapeTests(unittest.TestCase):
    def attrs(self):
        return dict(center_stone_type='Blue Topaz',center_stone_shape=None,finishing_type=None)

    def test_curb_chain_is_not_ambiguous_due_to_cable_metaphor(self):
        attrs=dict(product_type='Necklaces',chain_type=None)
        text='Buckle Curb Chain Necklace. Forged metal is carved into Cable-like S-curves, each link assembled into a chain.'
        self.assertEqual(fill_explicit_jewelry_details(attrs,text)['chain_type'],'Curb')

    def test_chain_constructions_and_locked_value(self):
        for text in ('Cable-like curves create a chain', 'Curb chain or Cable chain'):
            attrs=dict(product_type='Necklaces',chain_type=None)
            self.assertIsNone(fill_explicit_jewelry_details(attrs,text)['chain_type'])
        attrs=dict(product_type='Necklaces',chain_type='Rope')
        self.assertEqual(fill_explicit_jewelry_details(attrs,'Curb chain',{'chain_type':'Rope'})['chain_type'],'Rope')

    def test_cushion_cut_with_one_known_gemstone(self):
        result=fill_explicit_jewelry_details(self.attrs(),
            'Mini Cushion Cut Amulet in yellow gold. Sky blue topaz.',stone_options=['Blue Topaz','Diamond'])
        self.assertEqual(result['center_stone_shape'],'Cushion')

    def test_multiple_gems_or_outline_do_not_assign_cut(self):
        for text in ('Cushion cut blue topaz and diamonds', 'Cushion pendant with blue topaz'):
            result=fill_explicit_jewelry_details(self.attrs(),text,stone_options=['Blue Topaz','Diamond'])
            self.assertIsNone(result['center_stone_shape'])

    def test_prefilled_shape_and_finish_retained(self):
        attrs=self.attrs();attrs.update(center_stone_shape='Oval',finishing_type='Satin')
        result=fill_explicit_jewelry_details(attrs,'Cushion-cut Blue Topaz. High polish.',
            {'center_stone_shape':'Oval','finishing_type':'Satin'},['Blue Topaz'])
        self.assertEqual(result['center_stone_shape'],'Oval')
        self.assertEqual(result['finishing_type'],'Satin')

    def test_explicit_finish_and_mixed_finish(self):
        self.assertEqual(fill_explicit_jewelry_details(self.attrs(),'Polished finish')['finishing_type'],'High Polish')
        self.assertIsNone(fill_explicit_jewelry_details(self.attrs(),'Polished finish and satin finish')['finishing_type'])
