import asyncio
import json
import urllib.request
from fastmcp import Client

BASE_URL = "http://127.0.0.1:8010"

def check_health():
    with urllib.request.urlopen(f"{BASE_URL}/health", timeout=5) as resp:
        assert resp.status == 200, f"Expected 200, got {resp.status}"
        body = json.loads(resp.read().decode("utf-8"))
        print("Health HTTP 200:", body)

async def check_mcp():
    async with Client(f"{BASE_URL}/mcp") as client:
        tools = await client.list_tools()
        names = [t.name for t in tools]
        print("MCP Tools:", names)

        health = await client.call_tool("worker_health", {})
        print("worker_health:", health)

        routed = await client.call_tool("route_intent", {"user_text": "ping"})
        print("route_intent:", routed)

def main():
    check_health()
    asyncio.run(check_mcp())
    print("ALL CHECKS PASSED")

if __name__ == "__main__":
    main()
