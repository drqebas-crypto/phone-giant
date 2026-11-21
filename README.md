# phone-giant — a 35B LLM on your phone (Samsung S24)

Run a 35B-parameter model on a phone, at 12–16 tokens/second, with no cloud cost.

## What this is
A production setup for running Qwen3.6-35B-A3B (GGUF Q2_K, 12.3 GB) on a Samsung S24
(SM-S928B, Android 17, 12 GB RAM) using a patched llama.cpp build (v82, dotprod-only).
The engine is frozen — Check 3 spot-check 8/8, fixing all 3 misses of the previous build.

## Performance (measured on-device)
- Decode: 12–16 tok/s (foreground, full cpuset 0–7)
- Prompt eval: 6.6 tok/s
- Idle CPU: 0.0% (`--poll 0`)
- Memory: ~3.0 GB RSS (server + model)

## Key findings
- **CPUSET is the whole game**: a backgrounded Termux process is restricted to CPUs 0–1,5–6
  (0.10 tok/s). Launching via rish (UID 2000, Shizuku) keeps the full cpuset 0–7 even with
  another app in front. Battery exemption does NOT open the cpuset.
- **Thinking blocks**: Qwen3.6 thinks by default on the raw `/completion` endpoint.
  Disable at generation by prefilling the closed empty-think tail
  (`<|im_start|>assistant\n<think>\n\n</think>\n\n`), or use the chat endpoint with
  `enable_thinking: false`. Do NOT strip post-hoc — the model still burns tokens thinking.
- **Memory starvation, not heat**: long generations (512 tokens) stream ~15–17 GB through
  the pager and squeeze MemAvailable until LMKD kills SystemUI. Gate on MemAvailable
  (>=2500 MiB) and trim the pool (SIGUSR1) between runs.
- **Prefill is the bottleneck**: 6.6 tok/s means every 100 new input tokens costs ~15 s.
  Keep new input under ~350 tokens per turn; cache the system prompt.

## Files
- `llm-routerd.py` — v0 local proxy (port 8091). Modes: qa, draft_ar, draft_en, translate, json.
  Enforces MemAvailable/battery/input-token gates, Option B think-prefill, output sanity check,
  and logs every call to `~/logs/v82_savings.jsonl`. **Status: deployed, not yet proven working —
  the daemon starts but does not answer requests (under investigation).**
- `local-ask.py` — Termux CLI for the router (`ask`, `tr`, `draft`).
- `spotcheck_v82_final2.py` — thermal-safe spot-check runner (20 s pauses, MemAvailable gate,
  SIGUSR1 trim between cases).
- `spotcheck_v82_results_final_20261121.json` — Check 3 results (8/8).
- `deploy_v82_prod.sh`, `deploy_v82_stage1.sh` — deploy scripts (stage via /sdcard, then rish copy
  into /data/local/tmp/smolmaxxing).

## The model
Download Qwen3.6-35B-A3B Q2_K GGUF from Hugging Face (hyperionaidev/Qwen3.6-35B-A3B-phone-GGUF).
The 12.3 GB file is NOT included here. The v82 binary (dotprod-only llama.cpp build) is not
included — see the build notes in the repo for the patch.

## Guardrails (production)
- Thermal 3-band gate: Green <38.0°C, Yellow 38–40.5°C, Red >=41.0°C, Emergency >=44.0°C
  (battery temp + `dumpsys thermalservice` status).
- MemAvailable >=2500 MiB pre-flight gate; SIGUSR1 trim if <2000 MiB while idle.
- max_tokens ceiling 192–256 for normal requests.
- nice -n 10 on launch (ionice not supported on this device).

## Status
Engine frozen 2026-11-21. No more rebuilds. The router (llm-routerd v0) is the active work —
it is the piece that turns the local model into token savings by deflecting short text tasks
away from cloud agents.

## Credits
Built on [smolmaxxing](https://github.com/hyperionaidev/smolmaxxing) — the llama.cpp patch set
(MoE flash pager, repack cache, threading) that makes a 35B MoE model fit and run on a phone.
The v82 engine here is a dotprod-only build of that patched tree, plus the SIGUSR1 pool-trim
hook and cache fingerprint added by this project.
