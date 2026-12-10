import unittest
from unittest.mock import Mock
from service.product_media import bind_product_gallery, select_product_images, variant_reference_matches
from scripts.firecrawl_proxy import scrape


class ExactVariantGallery(unittest.TestCase):
    context = {'vendor_item_number':'P123-BLUE', 'upc_code':'123456789012'}
    page = 'https://merchant.test/item'
    photo = 'https://cdn.test/opaque.jpg'

    def variant(self, sku='P123-BLUE', **kwargs):
        return dict(sku=sku, images=[{'url':self.photo}], **kwargs)

    def candidate(self, variants, raw='Brand P123-BLUE'):
        images, evidence, summary=bind_product_gallery({'variants':variants},self.page,self.context,raw)
        return dict(url=self.page,images=images,image_evidence=evidence,
                    identity=dict(verified=True,raw_identifier_matches=['vendor_item_number'])),summary

    def test_exact_variant_can_bind_opaque_images_on_multi_variant_page(self):
        candidate,summary=self.candidate([self.variant('P123-RED'),self.variant()])
        self.assertEqual(select_product_images(candidate,context=self.context)[0],[self.photo])
        self.assertEqual(summary['exact_variant_count'],1)

    def test_model_only_and_raw_absence_cannot_bind_opaque_image(self):
        for variants,raw in [([self.variant('P123')],'P123'),([self.variant()],'Brand only')]:
            candidate,_=self.candidate(variants,raw)
            self.assertEqual(select_product_images(candidate,context=self.context)[0],[])

    def test_conflicting_gtin_and_duplicate_matches_rejected(self):
        for variants in ([self.variant(gtin='999999999999')],[self.variant(),self.variant()]):
            candidate,_=self.candidate(variants)
            self.assertEqual(select_product_images(candidate,context=self.context)[0],[])

    def test_identifier_binding_still_requires_verified_page_and_raw_match(self):
        for update in ({'verified':False},{'raw_identifier_matches':[]}):
            candidate,_=self.candidate([self.variant()]);candidate['identity'].update(update)
            self.assertEqual(select_product_images(candidate,context=self.context)[0],[])

    def test_wrong_page_and_upc_record_cannot_bind(self):
        candidate,_=self.candidate([self.variant()]);candidate['image_evidence'][0]['source_page']='other'
        self.assertEqual(select_product_images(candidate,context=self.context)[0],[])
        candidate,_=self.candidate([self.variant()]);candidate['source']='UPCitemdb'
        self.assertEqual(select_product_images(candidate,context=self.context)[0],[])

    def test_preferred_manufacturer_and_decimal_size_remain_exact(self):
        self.assertFalse(variant_reference_matches({'sku':'SHORT'},
            {'manufacturer_item_number':'FULL-BLUE','vendor_item_number':'SHORT'}))
        self.assertFalse(variant_reference_matches({'sku':'TA7B-102.5'},{'vendor_item_number':'TA7B-10.25'}))
        self.assertFalse(variant_reference_matches({'gtin':'123456789012'},self.context))

    def test_legacy_single_gallery_still_needs_filename(self):
        candidate,_=self.candidate([{'images':[self.photo]}])
        self.assertEqual(select_product_images(candidate,context=self.context)[0],[])
        candidate,_=self.candidate([{'images':['https://cdn.test/P123-BLUE.jpg']}])
        self.assertEqual(len(select_product_images(candidate,context=self.context)[0]),1)

    def test_on_model_and_artwork_not_admitted(self):
        candidate,_=self.candidate([self.variant()])
        for suffix in ('P123-BLUE-onmodel.jpg','store-logo.jpg'):
            url='https://cdn.test/'+suffix;candidate['images']=[url];candidate['image_evidence'][0]['url']=url
            self.assertEqual(select_product_images(candidate,context=self.context)[0],[])

    def test_proxy_carries_context_and_logs_binding_without_extra_requests(self):
        meter=Mock();meter.post.return_value={'data':{'markdown':'Brand P123-BLUE',
            'product':{'variants':[self.variant()]}}}
        result=scrape(self.page,{},meter=meter,context=self.context)
        self.assertEqual(result['image_evidence'][0]['source'],'product_variant_identifier')
        meter.post.assert_called_once()
        self.assertEqual(meter.event.call_args.args[0],'media_extraction')
        self.assertEqual(meter.event.call_args.kwargs['bound_image_count'],1)
