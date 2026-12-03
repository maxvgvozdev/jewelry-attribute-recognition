import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from service.firecrawl_usage import Meter, ProviderStopped, credits_used, is_pdf
from scripts.benchmark_recognition import summarize
from scripts import firecrawl_proxy as proxy


class UsageTests(unittest.TestCase):
    def test_reported_credit_locations(self):
        self.assertEqual(credits_used({'creditsUsed': 2}), 2)
        self.assertEqual(credits_used({'data': {'metadata': {'creditsUsed': 5}}}), 5)
        self.assertEqual(credits_used({'creditsUsed': 0}), 0)
        for body in ({}, {'creditsUsed': True}, {'creditsUsed': -1}, {'creditsUsed': '5'}):
            self.assertIsNone(credits_used(body))

    def test_pdf_detection(self):
        self.assertTrue(is_pdf('https://example.com/a%2EPDF?download=1'))
        self.assertFalse(is_pdf('https://example.com/item?file=pdf'))

    def test_quota_stops_without_retry_and_records(self):
        with tempfile.TemporaryDirectory() as directory:
            meter = Meter(directory=directory)
            response = Mock(status_code=402)
            response.json.return_value = {'success': False}
            with patch('service.firecrawl_usage.requests.post', return_value=response) as post:
                with self.assertRaises(ProviderStopped):
                    meter.post('scrape', {'Authorization': 'SECRET'}, {'url': 'https://example.com'}, 1)
                self.assertEqual(post.call_count, 1)
            raw = meter.path.read_text()
            self.assertNotIn('SECRET', raw)
            events = [json.loads(x) for x in raw.splitlines()]
            self.assertEqual(summarize(events)['unknown_calls'], 1)

    def test_billed_target_error_is_counted(self):
        with tempfile.TemporaryDirectory() as directory:
            meter = Meter(directory=directory)
            response = Mock(status_code=200)
            response.json.return_value = {'data': {'metadata': {'creditsUsed': 5, 'statusCode': 404}}}
            with patch('service.firecrawl_usage.requests.post', return_value=response):
                meter.post('scrape', {}, {'url': 'https://example.com'}, 1)
            events = [json.loads(x) for x in meter.path.read_text().splitlines()]
            self.assertEqual(summarize(events)['known_credits'], 5)

    def test_inflight_request_is_unknown(self):
        self.assertEqual(summarize([{'event': 'request', 'call_id': 'a'}])['unknown_calls'], 1)

    def test_pdf_not_sent(self):
        meter = Mock()
        with self.assertRaises(ValueError):
            proxy.scrape('https://example.com/a.pdf', {}, meter=meter)
        meter.post.assert_not_called()

    def test_redirect_pdf_is_rejected_with_parser_disabled(self):
        meter = Mock()
        meter.post.return_value = {'data': {'metadata': {'contentType': 'application/pdf'}}}
        with self.assertRaises(ValueError):
            proxy.scrape('https://example.com/download', {}, meter=meter)
        self.assertEqual(meter.post.call_args.args[2]['parsers'], [])

    def test_search_quota_propagates(self):
        with patch.object(proxy.sys, 'argv', ['proxy', 'search', 'Brand SKU', '--context']), \
             patch.object(proxy.sys.stdin, 'read', return_value='{}'), \
             patch.dict(proxy.os.environ, {'FIRECRAWL_API_KEY': 'secret'}), \
             patch.object(proxy, 'build_queries', return_value=['first', 'second']), \
             patch.object(proxy, 'Meter') as factory:
            factory.return_value.post.side_effect = ProviderStopped('402')
            with self.assertRaises(ProviderStopped):
                proxy.main()
            self.assertEqual(factory.return_value.post.call_count, 1)

class RunnerTests(unittest.TestCase):
    def run_batch(self, transport_error=False):
        from scripts import benchmark_recognition as runner
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'inputs.json'
            source.write_text(json.dumps([{'brand': 'Test', 'vendor_item_number': str(i)} for i in range(8)]))
            journal_dir = root / 'service' / 'logs' / 'firecrawl_usage'
            journal_dir.mkdir(parents=True)

            def respond(*args, **kwargs):
                if transport_error:
                    import requests
                    raise requests.Timeout()
                identifier = kwargs['headers']['X-Recognition-Trace']
                events = [{'event': 'request', 'call_id': 'a'},
                          {'event': 'response', 'call_id': 'a', 'credits': 5},
                          {'event': 'recognition_end', 'http_status': 404}]
                (journal_dir / (identifier + '.jsonl')).write_text('\n'.join(map(json.dumps, events)))
                return Mock(status_code=404, text='{"detail":"No match"}')

            with patch.object(runner, '__file__', str(root / 'scripts' / 'benchmark_recognition.py')), \
                 patch.object(runner.requests, 'post', side_effect=respond) as post, \
                 patch('sys.argv', ['benchmark', str(source)]), patch('builtins.print'):
                runner.main()
                count = post.call_count
            bundles = list((root / 'service' / 'logs').glob('benchmark_*.zip'))
            self.assertEqual(len(bundles), 1)
            return count

    def test_default_first_five_including_paid_no_matches(self):
        self.assertEqual(self.run_batch(), 5)

    def test_timeout_stops_without_retry(self):
        self.assertEqual(self.run_batch(transport_error=True), 1)
