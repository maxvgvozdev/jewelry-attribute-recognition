"""Per-recognition billing journal; no API keys or scraped content are persisted."""
import json
import time
import uuid
from pathlib import Path
from urllib.parse import unquote, urlsplit

import requests

LOG_DIR = Path(__file__).resolve().parent / 'logs' / 'firecrawl_usage'


def trace_id(value=None):
    try:
        return uuid.UUID(str(value)).hex
    except (ValueError, TypeError, AttributeError):
        return uuid.uuid4().hex


def is_pdf(url):
    return unquote(urlsplit(url).path).lower().endswith('.pdf')


def credits_used(body):
    data = body.get('data') or {}
    metadata = data.get('metadata') or {} if isinstance(data, dict) else {}
    for value in (body.get('creditsUsed'), metadata.get('creditsUsed')):
        if isinstance(value, (float, int)) and not isinstance(value, bool) and value >= 0:
            return value
    return None


class ProviderStopped(RuntimeError):
    pass


class Meter:
    def __init__(self, identifier=None, directory=None):
        self.trace = trace_id(identifier)
        directory = Path(directory) if directory is not None else LOG_DIR
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / (self.trace + '.jsonl')
        self.event('start')  # Ensure we can write before making any paid request.

    def event(self, kind, **values):
        with self.path.open('a', encoding='utf-8') as out:
            out.write(json.dumps(dict(trace_id=self.trace, event=kind, time=time.time(), **values)) + '\n')

    def post(self, endpoint, headers, payload, timeout):
        call_id = uuid.uuid4().hex
        self.event('request', call_id=call_id, endpoint=endpoint,
                   target=payload.get('url') or payload.get('query'))
        started = time.monotonic()
        response = None
        body = {}
        try:
            response = requests.post('https://api.firecrawl.dev/v2/' + endpoint,
                                     headers=headers, json=payload, timeout=timeout)
            try:
                body = response.json()
                if not isinstance(body, dict):
                    body = {}
            except ValueError:
                pass
            self.event('response', call_id=call_id, endpoint=endpoint,
                       http_status=response.status_code, credits=credits_used(body),
                       target_status=((body.get('data') or {}).get('metadata') or {}).get('statusCode') if isinstance(body.get('data'), dict) else None,
                       seconds=round(time.monotonic() - started, 3))
            if response.status_code in (401, 402, 403, 429):
                raise ProviderStopped('Firecrawl stopped: HTTP ' + str(response.status_code))
            response.raise_for_status()
            if body.get('success') is False:
                raise ValueError('Firecrawl returned success=false')
            return body
        except requests.RequestException:
            if response is None:
                self.event('response', call_id=call_id, endpoint=endpoint,
                           http_status=None, credits=None,
                           seconds=round(time.monotonic() - started, 3))
            raise
