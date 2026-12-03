"""Sequential local benchmark. Run on the API server; never retries a request."""
import argparse
import csv
import json
import time
import uuid
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

import requests


def summarize(events):
    sent = {e['call_id'] for e in events if e['event'] == 'request'}
    replies = {e['call_id']: e for e in events if e['event'] == 'response'}
    known = sum(e['credits'] for e in replies.values() if e.get('credits') is not None)
    unknown = len(sent - replies.keys()) + sum(e.get('credits') is None for e in replies.values())
    return dict(calls=len(sent), known_credits=known, unknown_calls=unknown)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('requests_file', type=Path)
    parser.add_argument('--limit', type=int, default=5)
    parser.add_argument('--start', type=int, default=0, help='Zero-based request offset')
    parser.add_argument('--credit-stop', type=float, default=100,
                        help='Stop BETWEEN products once recorded credits reach this value; not a hard cap')
    parser.add_argument('--url', default='http://127.0.0.1:8001')
    args = parser.parse_args()
    if urlsplit(args.url).hostname not in ('localhost', '127.0.0.1', '::1'):
        parser.error('Run on the API server and use a loopback URL to read its billing journal.')
    if args.limit < 1 or args.start < 0 or args.credit_stop <= 0:
        parser.error('Invalid limit, start or credit-stop')
    inputs = json.loads(args.requests_file.read_text(encoding='utf-8-sig'))
    if not isinstance(inputs, list) or not all(isinstance(x, dict) for x in inputs):
        parser.error('Expected a JSON array of BC request objects')
    service = Path(__file__).resolve().parent.parent / 'service'
    out = service / 'logs' / ('benchmark_' + time.strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:6])
    out.mkdir(parents=True)
    rows = []
    spent = 0
    try:
        for index, payload in enumerate(inputs[args.start:args.start + args.limit], args.start + 1):
            trace = uuid.uuid4().hex
            prefix = out / ('%02d' % index)
            prefix.with_suffix('.request.json').write_text(json.dumps(payload, indent=2), encoding='utf-8')
            started = time.monotonic()
            status = None
            error = ''
            try:
                response = requests.post(args.url.rstrip('/') + '/api/jewelry/recognize',
                                         json=payload, headers={'X-Recognition-Trace': trace}, timeout=2400)
                status = response.status_code
                prefix.with_suffix('.response.txt').write_text(response.text, encoding='utf-8')
            except requests.RequestException as exc:
                error = type(exc).__name__  # No retry: the server may still be spending credits.
            journal = service / 'logs' / 'firecrawl_usage' / (trace + '.jsonl')
            events = []
            if journal.exists():
                raw = journal.read_text(encoding='utf-8')
                prefix.with_suffix('.usage.jsonl').write_text(raw, encoding='utf-8')
                events = [json.loads(line) for line in raw.splitlines() if line]
            usage = summarize(events)
            complete = any(e['event'] == 'recognition_end' for e in events)
            row = dict(index=index, trace_id=trace, brand=payload.get('brand'),
                       vendor_item_number=payload.get('vendor_item_number'), http_status=status,
                       seconds=round(time.monotonic() - started, 2), **usage,
                       journal_complete=complete, error=error, quality_review='pending')
            rows.append(row)
            spent += usage['known_credits']
            (out / 'summary.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
            with (out / 'summary.csv').open('w', newline='', encoding='utf-8-sig') as file:
                writer = csv.DictWriter(file, fieldnames=list(row))
                writer.writeheader()
                writer.writerows(rows)
            print(json.dumps(row), flush=True)
            if error or not complete or usage['unknown_calls'] or status in (401, 402, 403, 429, 503) or spent >= args.credit_stop:
                print('Stopped: review journal/balance before continuing.', flush=True)
                break
    finally:
        with zipfile.ZipFile(str(out) + '.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
            for file in out.iterdir():
                archive.write(file, file.name)
        print('Results: ' + str(out) + '.zip', flush=True)


if __name__ == '__main__':
    main()
