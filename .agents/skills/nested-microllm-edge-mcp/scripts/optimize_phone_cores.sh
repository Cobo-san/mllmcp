#!/data/data/com.termux/files/usr/bin/bash
# Optimized Termux CPU Affinity & Governor Lock

echo "=== Optimizing Phone CPU Cores for FastMCP ==="

# 1. Determine CPU Core Layout
CORE_COUNT=$(nproc)
echo "Detected CPU cores: $CORE_COUNT"

# 2. Assign high-performance cores based on device topology
if [ "$CORE_COUNT" -eq 8 ]; then
    # octa-core devices usually map cores 4-7 as 'big' performance cores
    TARGET_CORES="4-7"
elif [ "$CORE_COUNT" -eq 4 ]; then
    TARGET_CORES="2-3"
else
    TARGET_CORES="0-$(($CORE_COUNT - 1))"
fi

echo "Targeting high-performance CPU cores: $TARGET_CORES"

# 3. Apply taskset execution to our local worker
# Launch llama-server bound strictly to performance cores
echo "Launching llama-server on big cores..."
taskset -c $TARGET_CORES llama-server   -m ./models/qwen2.5-0.5b-instruct-q4_k_m.gguf   --port 8080   -t 4   --mlock > llama_output.log 2>&1 &

sleep 2

# Launch local phone_mcp server bound to same performance cluster
echo "Launching phone_mcp on big cores..."
taskset -c $TARGET_CORES python phone_mcp.py --port 8000
