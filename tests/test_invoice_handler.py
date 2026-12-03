"""Run the real invoice handler against a stub local-model response."""
import ast
import io
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from test_invoice_attributes import TREE, FIELDS, OPTIONS, ENV


class InvoiceHandlerTests(unittest.TestCase):
    def run_handler(self, response):
        node=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name=='parse_invoice')
        node.decorator_list=[]
        with tempfile.TemporaryDirectory() as root:
            env=dict(logger=Mock(),ARTIFACTS_DIR=Path(root),datetime=datetime,
                UploadFile=object,File=lambda *args:None,
                _render_pdf_to_images=lambda _:['stub-image'],
                _ask_vision_llm_for_invoice=lambda _:response,
                WatchAttributes=SimpleNamespace(model_fields=FIELDS['WatchAttributes']),
                JewelryAttributes=SimpleNamespace(model_fields=FIELDS['JewelryAttributes']),
                VALID_BC365_OPTIONS=OPTIONS['VALID_BC365_OPTIONS'],
                _build_attributes_from_text_and_vision=lambda **kwargs:{},
                _normalize_to_bc365=ENV['_normalize_to_bc365'],
                InvoiceLineItem=lambda **kwargs:kwargs,InvoiceResponse=lambda **kwargs:kwargs)
            exec(compile(ast.Module(body=[node],type_ignores=[]),'handler','exec'),env)
            result=env['parse_invoice'](SimpleNamespace(filename='invoice.pdf',file=io.BytesIO(b'pdf-stub')))
            self.assertEqual(list(Path(root).iterdir()),[])
            return result

    def test_real_handler_uses_line_brand(self):
        result=self.run_handler({'vendor_name':'SWATCH GROUP','line_items':[
            {'sku':'TEST-123','brand':'Longines','category':'watch','description':'43MM AUTO'}]})
        self.assertEqual(result['line_items'][0]['attributes']['watch_brand'],'Longines')
        self.assertEqual(result['line_items'][0]['attributes']['movement_type'],'Automatic')

    def test_uncertainty_reaches_existing_response_fields(self):
        result=self.run_handler({'line_items':[{'sku':'UNCLEAR','sku_uncertain':True,
            'description':'Zirconium band','category':'jewelry'}]})
        self.assertTrue(result['needs_review'])
        self.assertIn('uncertain',result['review_reason'])
        self.assertIsNone(result['line_items'][0]['attributes']['center_stone_type'])

    def test_empty_response_is_not_silent_success(self):
        result=self.run_handler({})
        self.assertTrue(result['needs_review'])
        self.assertEqual(result['line_items'],[])


if __name__=='__main__':unittest.main()
