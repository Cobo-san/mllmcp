#!/data/data/com.termux/files/usr/bin/sh
export no_proxy=127.0.0.1,localhost
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY
termux-wake-lock

pgrep -x llama-server >/dev/null || \
  nohup ~/llama.cpp/build/bin/llama-server \
    -m ~/models/qwen2.5-0.5b-instruct-q4_k_m.gguf \
    --host 127.0.0.1 --port 8080 \
    -t 4 -c 1024 -np 1 --cache-type-k q8_0 --cache-type-v q8_0 \
    > ~/llama.log 2>&1 &

pgrep -f microllm_mcp.py >/dev/null || \
  nohup python ~/3ai_mcp/microllm_mcp.py > ~/mcp.log 2>&1 &
