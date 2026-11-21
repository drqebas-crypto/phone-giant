#!/data/data/com.termux/files/usr/bin/bash
# Deploy v82 as production, launched via rish (UID 2000) for full cpuset 0-7.
# Preserves pre-i8mm fallback at ~/llm/bin/llama-server (untouched).
# Owner "Next" 2026-11-20 ~22:04.
set -u
cd ~/llm || exit 1
TS=$(date +%Y%m%d_%H%M%S)
LOG=~/llm/bench_results/deploy_v82_prod_${TS}.log
mkdir -p ~/llm/bench_results
log(){ echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
STAGE=/data/local/tmp/smolmaxxing
log "=== deploy v82 as production ==="
log "preserving fallback: ~/llm/bin/llama-server md5 $(md5sum ~/llm/bin/llama-server 2>/dev/null | cut -d' ' -f1)"
cp -f ~/llm/trim-test/llama-server-v82 ~/llm/bin/llama-server-v82 2>/dev/null
log "production binary ~/llm/bin/llama-server-v82 md5 $(md5sum ~/llm/bin/llama-server-v82 2>/dev/null | cut -d' ' -f1)"
log "staging under $STAGE (rish UID 2000 cannot traverse Termux 0700 home)"
mkdir -p "$STAGE/cache" 2>/dev/null
cp -f ~/llm/trim-test/llama-server-v82 "$STAGE/llama-server" 2>/dev/null
log "staged binary md5 $(md5sum "$STAGE/llama-server" 2>/dev/null | cut -d' ' -f1)"
log "copying model (12.3 GB)..."
cp -f ~/llm/q36-q2-full.gguf "$STAGE/q36-q2-full.gguf" 2>/dev/null
log "model md5 $(md5sum "$STAGE/q36-q2-full.gguf" 2>/dev/null | cut -d' ' -f1)"
log "copying v82 cache (12 GB)..."
cp -f ~/llm/cache/q36f.11962859520.da7b8a04db2b7176 "$STAGE/cache/q36f.11962859520.da7b8a04db2b7176" 2>/dev/null
cp -f ~/llm/cache/q36f.11962859520.da7b8a04db2b7176.ok "$STAGE/cache/q36f.11962859520.da7b8a04db2b7176.ok" 2>/dev/null
ls -la "$STAGE" "$STAGE/cache" 2>/dev/null | tee -a "$LOG"
chmod 755 "$STAGE/llama-server" 2>/dev/null
chmod 644 "$STAGE/q36-q2-full.gguf" "$STAGE/cache/q36f.11962859520.da7b8a04db2b7176" 2>/dev/null
log "=== staging done, writing rish launch script ==="
cat > "$STAGE/start_prod.sh" <<'EOS'
#!/system/bin/sh
cd /data/local/tmp/smolmaxxing || exit 1
export GGML_MOE_PAGER=1
export GGML_REPACK_CACHE=$PWD/cache/q36f
export GGML_MOE_POOL=80
export GGML_MOE_READERS=2
export GGML_MOE_READER_CPUS=0,1
export GGML_MOE_PREFETCH_AHEAD=1
export GGML_MOE_PREFETCH_K=4
export GGML_MOE_BIAS=0.02
export GGML_MOE_LFU=0.95
export GGML_MOE_STATS=1
exec ./llama-server -m q36-q2-full.gguf -c 1024 -np 1 --host 127.0.0.1 --port 8090 --reasoning off -fa on -ctk q8_0 -ctv q8_0 -b 32 -ub 16 -t 3 --cpu-range 2-4 -tb 4 --cpu-range-batch 2-5 --poll 0 --fit off --repeat-penalty 1.15 --repeat-last-n 256 > /data/local/tmp/smolmaxxing/server.log 2>&1
EOS
chmod 755 "$STAGE/start_prod.sh" 2>/dev/null
log "launch script written: $STAGE/start_prod.sh"
log "=== deploy done (server NOT started yet; launch via rish next) ==="
