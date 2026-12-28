# Skill: verify-mesh
When asked to verify the `mllmcp` stack:
1. Run `~/miimpc/.venv/bin/python3 -m py_compile nested_microllm_mcp/microllm_mcp.py chromebook/test_mcp.py`
2. Probe `curl -sf http://127.0.0.1:8010/health`
3. Run `~/miimpc/.venv/bin/python3 chromebook/test_mcp.py`
4. Run `timeout 20s ~/miimpc/.venv/bin/python3 -m pytest --collect-only -q`
Report exact pass/fail lines without modifying files unless requested.
