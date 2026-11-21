#!/usr/bin/env python3
"""llm-routerd v0 — thin local proxy in front of v82 (Neon spec, 2026-11-21).
Listens on 127.0.0.1:8091. POST /ask {mode, text} -> {status, answer} or ESCALATE_CLOUD.
Modes: qa | draft_ar | draft_en | translate | json.
Gates: MemAvailable >=2500 MiB, input <=400 tokens (est.), n_predict <=256, battery <38C.
Sanity check on output; logs every call to ~/logs/v82_savings.jsonl."""
import json, re, time, subprocess, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

V82 = 'http://127.0.0.1:8090/completion'
TAIL = '<|im_start|>assistant\n<think>\n\n</think>\n\n'
LOG = '/data/data/com.termux/files/home/logs/v82_savings.jsonl'

SYSTEM = {
    'qa': 'Answer briefly and directly. No preamble, no reasoning.',
    'draft_ar': 'You write short polite Arabic messages for a neurology clinic. Reply with the message only.',
    'draft_en': 'You write short polite English messages for a neurology clinic. Reply with the message only.',
    'translate': 'Translate the following text. Reply with the translation only, no explanation.',
    'json': 'Reply with a single JSON object only. No other text.',
}

def est_tokens(s):
    # rough: ~4 chars per token for English, ~2 for Arabic (conservative)
    return max(1, len(s) // 3)

def memavail_mib():
    try:
        m = re.search(r'MemAvailable:\s*(\d+)', open('/proc/meminfo').read())
        return int(m.group(1)) / 1024.0 if m else None
    except Exception:
        return None

def battery_c():
    try:
        out = subprocess.run(['sh', '/data/data/com.termux/files/home/shizuku/rish', '-c', 'dumpsys battery'],
                             capture_output=True, text=True, timeout=10).stdout
        m = re.search(r'temperature:\s*(\d+)', out)
        return int(m.group(1)) / 10.0 if m else None
    except Exception:
        return None

def sanity(answer, mode):
    """Return None if OK, else a reason string."""
    a = answer.strip()
    if not a:
        return 'empty'
    if '<think>' in a or '<|im_end|>' in a or '<|im_start|>' in a:
        return 'leaked-tags'
    # loop: same 30-char chunk repeated 3+ times
    for i in range(0, max(0, len(a) - 30), 10):
        if a.count(a[i:i+30]) >= 4:
            return 'loop'
    if mode == 'draft_ar' and not re.search(r'[\u0600-\u06FF]', a):
        return 'no-arabic'
    if mode == 'json':
        try:
            json.loads(a)
        except Exception:
            return 'bad-json'
    return None

def call_v82(prompt, n_predict):
    body = json.dumps({
        'prompt': prompt + TAIL,
        'n_predict': n_predict,
        'temperature': 0,
        'cache_prompt': True,
    }).encode()
    req = urllib.request.Request(V82, data=body, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=180) as r:
        d = json.load(r)
    ans = d.get('content', '')
    t = d.get('timings', {})
    return ans, t.get('predicted_n', 0), t.get('prompt_n', 0)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_POST(self):
        t0 = time.time()
        try:
            n = int(self.headers.get('Content-Length', 0))
            req = json.loads(self.rfile.read(n) or b'{}')
        except Exception:
            self._send(400, {'status': 'ESCALATE_CLOUD', 'reason': 'bad-request'})
            return
        mode = req.get('mode', 'qa')
        text = (req.get('text') or '').strip()
        if mode not in SYSTEM or not text:
            self._send(400, {'status': 'ESCALATE_CLOUD', 'reason': 'bad-mode-or-empty'})
            return
        # gates
        ma = memavail_mib()
        if ma is not None and ma < 2500:
            self._log(mode, 0, 0, t0, 'escalated_mem')
            self._send(200, {'status': 'ESCALATE_CLOUD', 'reason': f'MemAvailable {ma:.0f} MiB < 2500'})
            return
        bt = battery_c()
        if bt is not None and bt >= 38.0:
            self._log(mode, 0, 0, t0, 'escalated_battery')
            self._send(200, {'status': 'ESCALATE_CLOUD', 'reason': f'battery {bt}C >= 38'})
            return
        prompt = SYSTEM[mode] + '\n\n' + text
        ptok = est_tokens(prompt)
        if ptok > 400:
            self._log(mode, ptok, 0, t0, 'escalated_tokens')
            self._send(200, {'status': 'ESCALATE_CLOUD', 'reason': f'input ~{ptok} tokens > 400'})
            return
        n_pred = 256 if mode in ('draft_ar', 'draft_en') else 192
        try:
            ans, gtok, _ = call_v82(prompt, n_pred)
        except Exception as e:
            self._log(mode, ptok, 0, t0, 'escalated_v82_error')
            self._send(200, {'status': 'ESCALATE_CLOUD', 'reason': f'v82 error: {e}'})
            return
        bad = sanity(ans, mode)
        if bad:
            self._log(mode, ptok, gtok, t0, f'escalated_sanity_{bad}')
            self._send(200, {'status': 'ESCALATE_CLOUD', 'reason': f'sanity: {bad}'})
            return
        self._log(mode, ptok, gtok, t0, 'served_local')
        self._send(200, {'status': 'served_local', 'answer': ans.strip()})
    def _log(self, mode, ptok, gtok, t0, status):
        try:
            import os
            os.makedirs('/data/data/com.termux/files/home/logs', exist_ok=True)
            with open(LOG, 'a') as f:
                f.write(json.dumps({
                    'ts': time.strftime('%Y-%m-%dT%H:%M:%S'),
                    'mode': mode, 'prompt_tok': ptok, 'gen_tok': gtok,
                    'wall_s': round(time.time() - t0, 1), 'status': status,
                }) + '\n')
        except Exception:
            pass

if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', 8091), H).serve_forever()
