"""대화 테스트 TTFT 측정 — 가짜 SKIX(SSE) 서버로 측정값과 즉시 전달을 확인한다. DB·키 불필요."""
import http.client
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _import_proxy_server():
    """proxy_server 는 import 시점에 sys.stdout/err 을 새 래퍼로 바꾼다 — pytest 캡처 객체를 되돌린다."""
    out, err = sys.stdout, sys.stderr
    try:
        import proxy_server as ps
        for stream, orig in ((sys.stdout, out), (sys.stderr, err)):
            if stream is not orig:
                stream.detach()   # 래퍼가 GC 될 때 캡처 버퍼까지 닫지 않게 한다
        return ps
    finally:
        sys.stdout, sys.stderr = out, err


proxy_server = _import_proxy_server()

FIRST_TOKEN_DELAY = 0.4   # 요청 수신 → 첫 답변
REST_DELAY = 1.0          # 첫 답변 → 나머지


class FakeSkix(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def _event(self, obj):
        data = f'data: {json.dumps(obj)}\n\n'.encode()
        self.wfile.write(f'{len(data):x}\r\n'.encode() + data + b'\r\n')
        self.wfile.flush()

    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length', 0)))
        received = time.perf_counter()
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Transfer-Encoding', 'chunked')
        self.end_headers()
        self._event({'type': 'PROGRESS', 'display_message': '검색 중'})
        self._event({'type': 'GENERATION', 'text': ''})   # 빈 조각은 첫 답변이 아니다
        time.sleep(FIRST_TOKEN_DELAY)
        self.server.first_token_ms = (time.perf_counter() - received) * 1000
        self._event({'type': 'GENERATION', 'text': '안녕'})
        time.sleep(REST_DELAY)
        self._event({'type': 'GENERATION', 'text': '하세요'})
        self._event({'type': 'STOP'})
        self.wfile.write(b'0\r\n\r\n')


def _serve(handler):
    srv = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


@pytest.fixture
def servers(monkeypatch):
    monkeypatch.setattr(proxy_server.db, 'get_settings',
                        lambda *a, **k: {'openaiKey': 'test', 'enableLlmEval': True})
    monkeypatch.setattr(proxy_server.ProxyHandler, '_effective_env', lambda self, s: 'dev')
    monkeypatch.setattr(proxy_server.ProxyHandler, '_get_tester_info', lambda self: None)
    monkeypatch.setattr(proxy_server.ProxyHandler, '_is_advisor_blocked', lambda self, p, m: False)
    monkeypatch.setattr(proxy_server.db, 'add_message', lambda *a, **k: 'msg-1')
    monkeypatch.setattr(proxy_server.db, 'get_conversation', lambda *a, **k: {'title': 't'})
    skix, host = _serve(FakeSkix), _serve(proxy_server.ProxyHandler)
    yield skix, host
    for s in (skix, host):
        s.shutdown()
        s.server_close()


def _ask(skix, host, extra=None):
    """(이벤트, 수신 경과초) 목록을 돌려준다."""
    conn = http.client.HTTPConnection('127.0.0.1', host.server_port, timeout=10)
    headers = {'Content-Type': 'application/json', 'X-Conversation-Id': 'conv-1',
               'X-Target-URL': f'http://127.0.0.1:{skix.server_port}/api/service/conversations/X'}
    headers.update(extra or {})
    start = time.perf_counter()
    conn.request('POST', '/', body=json.dumps({'query': 'q'}), headers=headers)
    resp = conn.getresponse()
    events = []
    for line in iter(resp.readline, b''):
        if line.startswith(b'data:'):
            events.append((json.loads(line[5:]), time.perf_counter() - start))
    conn.close()
    return events


def test_ttft_matches_upstream_and_is_relayed_immediately(servers):
    skix, host = servers
    events = _ask(skix, host)
    types = [e['type'] for e, _ in events]
    assert types == ['PROGRESS', 'GENERATION', 'GENERATION', 'TTFT', 'GENERATION', 'STOP']

    ttft = events[3][0]
    # 가짜 서버가 실제로 첫 글자를 낸 시점과 100ms 안에서 일치 (CI 부하 여유 포함)
    assert 0 <= ttft['ttftMs'] - skix.first_token_ms < 100
    assert ttft['firstTokenAt'] - ttft['sentAt'] == pytest.approx(ttft['ttftMs'], abs=0.2)

    # 4KB 가 차기를 기다리지 않고 첫 글자가 나머지보다 먼저 화면에 닿는다
    assert events[4][1] - events[2][1] > REST_DELAY * 0.8


@pytest.mark.parametrize('headers,expected', [({'X-Skip-Eval': '1'}, 0), ({}, 1)])
def test_skip_eval_header(servers, monkeypatch, headers, expected):
    skix, host = servers
    calls = []
    monkeypatch.setattr(proxy_server, '_evaluate_gpt', lambda *a, **k: calls.append(1))
    _ask(skix, host, headers)
    time.sleep(0.3)
    assert len(calls) == expected
