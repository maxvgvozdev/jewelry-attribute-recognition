"""Exercise the real workflow function without loading Windows service dependencies."""
import ast
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

class HTTPException(Exception):
    def __init__(self, status_code, detail):
        self.status_code, self.detail = status_code, detail

class Lookup:
    def __init__(self, **values):
        self.__dict__.update(cross_confirmed=False, **values)
    def dict(self):
        return self.__dict__

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse(Path("service/api.py").read_text())
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run_jewelry_workflow")
        self.search = Mock(return_value={"data": [{"url": "https://example.com/item",
            "description": "Silver bracelet", "images": [], "identity": {
                "verified": True, "matched_identifiers": ["vendor_item_number"]}}]})
        self.env = dict(Optional=__import__("typing").Optional,
            Dict=__import__("typing").Dict, Any=__import__("typing").Any,
            List=__import__("typing").List, JewelryRequest=object, ImageEvidence=object,
            LookupInfo=Lookup, HTTPException=HTTPException, logger=Mock(), VALID_BC365_OPTIONS={},
            _run_firecrawl_search=self.search, _run_firecrawl_scrape=self.search,
            _check_upc=Mock(return_value={"found": True}),
            _build_attributes_from_text_and_vision=Mock(return_value={"product_type": "Bracelets"}),
            _normalize_to_bc365=lambda key, value, category: value)
        exec(compile(ast.Module(body=[node], type_ignores=[]), "workflow", "exec"), self.env)
        self.payload = SimpleNamespace(category="Bracelets", brand="John Hardy",
            vendor_item_number="254069", manufacturer_item_number="", upc_code="",
            source_url="", description="Icon Silver 6.5mm with pusher clasp")

    def test_existing_bc_prefill_is_passed_to_search(self):
        attrs = {"metal_type": "STSILVER", "center_stone_type": "Blue Sapphire"}
        result = self.env["run_jewelry_workflow"](self.payload, attrs)
        context = self.search.call_args.args[1]
        self.assertEqual(context["attributes"]["center_stone_type"], "Blue Sapphire")
        self.assertEqual(context["attributes"]["product_type"], "Bracelets")
        self.assertEqual(context["description"], "")
        self.assertEqual(result["evidence"]["text"], "Silver bracelet")
        self.assertNotEqual(result["confidence"]["overall"], "high")

    def test_unverified_result_stops_before_attributes(self):
        self.search.return_value = {"data": [], "rejected": []}
        with self.assertRaises(HTTPException) as error:
            self.env["run_jewelry_workflow"](self.payload)
        self.assertEqual(error.exception.status_code, 404)
        self.env["_build_attributes_from_text_and_vision"].assert_not_called()

    def test_source_url_uses_same_context(self):
        self.payload.source_url = "https://example.com/item"
        self.env["run_jewelry_workflow"](self.payload, {"product_type": "Bracelets"})
        self.assertEqual(self.search.call_args.args[0], self.payload.source_url)
        self.assertEqual(self.search.call_args.args[1]["vendor_item_number"], "254069")

    def test_upc_record_fallback_when_search_has_no_match(self):
        from service.upc_lookup import parse_record
        self.payload.upc_code = "825429254069"
        self.env["_check_upc"].return_value = parse_record({"items": [{
            "upc": self.payload.upc_code, "brand": "John Hardy",
            "title": "Icon Bracelet", "description": "Sterling silver with Blue Sapphire"
        }]}, self.payload.upc_code)
        self.search.return_value = {"data": []}
        result = self.env["run_jewelry_workflow"](self.payload, {"metal_type": "STSILVER"})
        self.assertIn("upcitemdb.com", result["item"]["resolved_item_url"])
        self.assertIn("Blue Sapphire", result["evidence"]["text"])
        self.assertIn("upc_record", self.search.call_args.args[1])

    def test_conflicting_upc_brand_cannot_supply_fallback(self):
        from service.upc_lookup import parse_record
        self.payload.upc_code = "825429254069"
        self.env["_check_upc"].return_value = parse_record({"items": [{
            "upc": self.payload.upc_code, "brand": "Other", "title": "Bracelet"
        }]}, self.payload.upc_code)
        self.search.return_value = {"data": []}
        with self.assertRaises(HTTPException):
            self.env["run_jewelry_workflow"](self.payload)
        self.assertNotIn("upc_record", self.search.call_args.args[1])

    def test_discovery_failure_is_distinct_from_no_match(self):
        self.search.side_effect = RuntimeError("service down")
        with self.assertRaises(HTTPException) as error:
            self.env["run_jewelry_workflow"](self.payload)
        self.assertEqual(error.exception.status_code, 502)

    def test_provider_stop_is_not_hidden_by_upc_fallback(self):
        from service.upc_lookup import parse_record
        self.payload.upc_code = "825429254069"
        self.env["_check_upc"].return_value = parse_record({"items": [{
            "upc": self.payload.upc_code, "brand": "John Hardy",
            "title": "Icon Bracelet", "description": "Sterling silver"
        }]}, self.payload.upc_code)
        self.search.side_effect = HTTPException(status_code=503, detail="Quota stopped")
        with self.assertRaises(HTTPException) as error:
            self.env["run_jewelry_workflow"](self.payload, trace_id="test-trace")
        self.assertEqual(error.exception.status_code, 503)
        self.assertEqual(self.search.call_args.args[1]["trace_id"], "test-trace")

    def test_unbound_upc_and_og_images_never_reach_vision(self):
        from service.upc_lookup import parse_record
        self.payload.upc_code = "825429254069"
        self.env["_check_upc"].return_value = parse_record({"items": [{
            "upc": self.payload.upc_code, "brand": "John Hardy", "title": "Silver Bracelet",
            "images": ["https://cdn.test/opaque.jpeg", "https://cdn.test/wrong_14k.jpg"]
        }]}, self.payload.upc_code)
        self.search.return_value["data"][0]["images"] = ["https://cdn.test/og.jpeg"]
        self.env["_download_image"] = Mock()
        self.env["_analyze_image"] = Mock()
        result = self.env["run_jewelry_workflow"](self.payload)
        self.env["_download_image"].assert_not_called()
        self.env["_analyze_image"].assert_not_called()
        self.assertEqual(result["evidence"]["images"], [])
        self.assertEqual(result["confidence"]["overall"], "low")
        self.assertTrue(any("Excluded 3" in note for note in result["confidence"]["notes"]))

    def test_bound_gallery_can_reach_vision_without_invented_angle(self):
        from datetime import datetime
        from types import SimpleNamespace
        page = self.search.return_value["data"][0]
        url = "https://cdn.test/254069.jpg"
        page["images"] = [url]
        page["image_evidence"] = [{"url": url, "source": "product_variant",
                                   "source_page": page["url"]}]
        self.env.update(datetime=datetime, ARTIFACTS_DIR=Path("unused-artifacts"),
            VISION_EXTRACTION_PROMPT="test", _download_image=Mock(return_value="unused.jpg"),
            _analyze_image=Mock(return_value={"analysis": "{}"}),
            ImageEvidence=lambda **values: SimpleNamespace(dict=lambda: values))
        result = self.env["run_jewelry_workflow"](self.payload)
        self.env["_analyze_image"].assert_called_once()
        self.assertEqual(result["evidence"]["images"][0]["view_type"], "additional")

    def test_same_page_wrong_variant_never_reaches_download(self):
        page = self.search.return_value["data"][0]
        self.payload.vendor_item_number = "STYLEBLUE"
        url = "https://cdn.test/STYLERED.jpg"
        page["images"] = [url]
        page["image_evidence"] = [{"url": url, "source": "product_variant",
                                   "source_page": page["url"]}]
        self.env["_download_image"] = Mock()
        self.env["_analyze_image"] = Mock()
        result = self.env["run_jewelry_workflow"](self.payload)
        self.env["_download_image"].assert_not_called()
        self.env["_analyze_image"].assert_not_called()
        self.assertEqual(result["evidence"]["images"], [])

    def test_workflow_clears_excluded_chain_after_inference(self):
        page = self.search.return_value["data"][0]
        page["description"] = "Amulet only; chain not included. Green onyx."
        self.env["_build_attributes_from_text_and_vision"].return_value = {
            "product_type": "Enhancers", "chain_type": "Box", "clasp_type": "Lobster",
            "center_stone_type": "Diamond"}
        self.env["VALID_BC365_OPTIONS"] = {"center_stone_type": ["Diamond", "Green onyx"]}
        result = self.env["run_jewelry_workflow"](self.payload)
        self.assertIsNone(result["attributes"]["chain_type"])
        self.assertIsNone(result["attributes"]["clasp_type"])
        self.assertTrue(any("green onyx" in note for note in result["confidence"]["notes"]))

if __name__ == "__main__":
    unittest.main()
