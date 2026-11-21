#!/data/data/com.termux/files/usr/bin/bash
# Deploy v82 as production via rish staging — STAGE 1 (Termux side).
# Termux (u0_a866) cannot write /data/local/tmp (shell-owned 2770) and rish
# (UID 2000) cannot read Termux 0700 home, so stage via world-readable /sdcard.
# Owner "Next" 2026-11-20 ~22:04. Fix for the failed first deploy.
set -u
cd ~/llm || exit 1
TS=$(date +%Y%m%d_%H%M%S)
LOG=~/llm/bench_results/deploy_v82_stage1_${TS}.log
mkdir -p ~/llm/bench_results
log(){ echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
STAGE=/sdcard/Download/smolmaxxing-stage
log "=== deploy v82 STAGE 1: Termux -> /sdcard ==="
log "fallback preserved: ~/llm/bin/llama-server md5 $(md5sum ~/llm/bin/llama-server 2>/dev/null | cut -d' ' -f1)"
mkdir -p "$STAGE/cache"
log "copying v82 binary (200 MB)..."
cp -f ~/llm/trim-test/llama-server-v82 "$STAGE/llama-server" && log "binary ok md5 $(md5sum "$STAGE/llama-server" | cut -d' ' -f1)"
log "copying model (12.3 GB)..."
cp -f ~/llm/q36-q2-full.gguf "$STAGE/q36-q2-full.gguf" && log "model ok md5 $(md5sum "$STAGE/q36-q2-full.gguf" | cut -d' ' -f1)"
log "copying v82 cache (12 GB)..."
cp -f ~/llm/cache/q36f.11962859520.da7b8a04db2b7176 "$STAGE/cache/q36f.11962859520.da7b8a04db2b7176" && log "cache ok"
cp -f ~/llm/cache/q36f.11962859520.da7b8a04db2b7176.ok "$STAGE/cache/q36f.11962859520.da7b8a04db2b7176.ok" && log "cache .ok ok"
chmod 644 "$STAGE/llama-server" "$STAGE/q36-q2-full.gguf" "$STAGE/cache/q36f.11962859520.da7b8a04db2b7176" 2>/dev/null
ls -la "$STAGE" "$STAGE/cache" 2>/dev/null | tee -a "$LOG"
log "=== STAGE 1 done: files at $STAGE, world-readable for rish ==="
