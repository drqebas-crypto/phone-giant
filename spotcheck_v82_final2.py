#!/usr/bin/env python3
"""Check 3 completion v2: trim pool between cases so MemAvailable stays >=2500 MiB.
Option B closed empty-think tail. 5 cases D01,E01,C03,C06,D09 at n_predict 128 (160 E01),
20 s pause, battery <38C, MemAvailable >=2500 MiB (trim + dummy request if low)."""
import json, urllib.request, time, subprocess, re, sys

HOME = '/data/data/com.termux/files/home'
CASES = HOME + '/spotcheck_v82.json'
OUT = HOME + '/spotcheck_v82_results.json'
TAIL = '<|im_start|>assistant\n<think>\n\n</think>\n\n'

def battery_c():
    try:
        out = subprocess.run(['dumpsys', 'battery'], capture_output=True, text=True, timeout=15).stdout
        m = re.search(r'temperature:\s*(\d+)', out)
        return int(m.group(1)) / 10.0 if m else None
    except Exception:
        return None

def memavail_mib():
    try:
        out = open('/proc/meminfo').read()
        m = re.search(r'MemAvailable:\s*(\d+)', out)
        return int(m.group(1)) / 1024.0 if m else None
    except Exception:
        return None

def server_pid():
    try:
        out = subprocess.run(['sh', '/data/data/com.termux/files/home/shizuku/rish', '-c', 'pidof llama-server'],
                             capture_output=True, text=True, timeout=15).stdout.strip()
        return out.split()[0] if out else None
    except Exception:
        return None

def trim_pool():
    """Send SIGUSR1 via rish, then a 1-token dummy request to trigger the trim."""
    pid = server_pid()
    if not pid:
        print('  trim: no server pid', flush=True)
        return False
    subprocess.run(['sh', '/data/data/com.termux/files/home/shizuku/rish', '-c', f'kill -USR1 {pid}'],
                   capture_output=True, timeout=15)
    # dummy 1-token request triggers mp_touch -> trim fires
    try:
        body = json.dumps({"prompt": "Hi" + TAIL, "n_predict": 1, "temperature": 0}).encode()
        req = urllib.request.Request('http://127.0.0.1:8090/completion',
                                     data=body, headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=60) as r:
            json.load(r)
    except Exception as e:
        print(f'  trim dummy request failed: {e}', flush=True)
    time.sleep(3)
    return True

def complete(prompt, n_predict):
    body = json.dumps({
        "prompt": prompt + TAIL,
        "n_predict": n_predict,
        "temperature": 0,
    }).encode()
    req = urllib.request.Request(
        'http://127.0.0.1:8090/completion',
        data=body, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=180) as r:
        d = json.load(r)
    ans = d.get('content', '')
    t = d.get('timings', {})
    dtps = t.get('predicted_n', 0) / (t.get('predicted_ms', 1) / 1000.0)
    return ans, dtps

# --- Probe: A05, 16 tokens ---
print('--- PROBE A05 (16 tokens) ---', flush=True)
ans, dtps = complete('What is 7 \u00d7 8 + 9? Answer with the number only.', 16)
print(f'probe answer: {ans!r}', flush=True)
if '<think>' in ans or not ans.strip().startswith('65'):
    print('PROBE FAIL', flush=True)
    sys.exit(1)
print('PROBE PASS: token 1 is 65, zero reasoning tags', flush=True)

# --- 5 cases: D01, E01, C03, C06, D09 (D01 already done in prior run; re-run for a clean file) ---
cases = json.load(open(CASES))
by_id = {c['id']: c for c in cases}
order = ['D01', 'E01', 'C03', 'C06', 'D09']
results = []
for i, cid in enumerate(order):
    c = by_id[cid]
    bt = battery_c()
    ma = memavail_mib()
    print(f'[{cid}] battery {bt}C | MemAvailable {ma:.0f} MiB', flush=True)
    if bt is not None and bt >= 38.0:
        print(f'ABORT: battery {bt}C >= 38.0C gate', flush=True)
        break
    if ma is not None and ma < 2500:
        print(f'  MemAvailable low, trimming pool...', flush=True)
        trim_pool()
        ma = memavail_mib()
        print(f'  after trim: MemAvailable {ma:.0f} MiB', flush=True)
        if ma is not None and ma < 2500:
            print(f'ABORT: MemAvailable still {ma:.0f} MiB < 2500 MiB gate', flush=True)
            break
    n_pred = 160 if cid == 'E01' else 128
    ans, dtps = complete(c['prompt'], n_pred)
    ans = ans.strip()
    results.append({
        'id': c['id'], 'category': c['category'],
        'expected': c['expected'], 'answer': ans,
        'decode_tps': round(dtps, 2),
    })
    print(f"{c['id']} | decode {dtps:.2f} tok/s | expected: {str(c['expected'])[:60]}", flush=True)
    print(f"   answer: {ans[:300]}", flush=True)
    # trim pool after each case so the next case starts with headroom
    if i < len(order) - 1:
        print('   trimming pool + pausing 20 s...', flush=True)
        trim_pool()
        time.sleep(20)
json.dump(results, open(OUT, 'w'), indent=1)
print(f'--- done, {len(results)} cases ---', flush=True)
