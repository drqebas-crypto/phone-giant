#!/usr/bin/env python3
"""Termux CLI for llm-routerd v0: ask / tr / draft.
Usage: ask <question> | tr <text> | draft <ar|en> <text>"""
import json, sys, urllib.request

MODES = {'ask': 'qa', 'tr': 'translate', 'draft': None}

def call(mode, text):
    body = json.dumps({'mode': mode, 'text': text}).encode()
    req = urllib.request.Request('http://127.0.0.1:8091/ask', data=body,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=200) as r:
        return json.load(r)

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'ask'
    if cmd == 'draft':
        lang = sys.argv[2] if len(sys.argv) > 2 else 'ar'
        mode = 'draft_ar' if lang == 'ar' else 'draft_en'
        text = ' '.join(sys.argv[3:])
    elif cmd == 'tr':
        mode, text = 'translate', ' '.join(sys.argv[2:])
    else:
        mode, text = 'qa', ' '.join(sys.argv[2:] if cmd == 'ask' else sys.argv[1:])
    if not text:
        print('usage: ask <question> | tr <text> | draft <ar|en> <text>')
        sys.exit(1)
    d = call(mode, text)
    if d.get('status') == 'served_local':
        print(d['answer'])
    else:
        print(f"ESCALATE_CLOUD: {d.get('reason', '')}")
        sys.exit(2)
