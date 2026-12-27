#!/usr/bin/env python3
"""CLI wrapper: python3 synaptic_cmd.py "/createbrain 15" """
import json, sys
sys.path.insert(0, "/content")
import synaptic_neural_mcp_optimizer as snmo
if len(sys.argv) < 2:
    sys.exit("usage: synaptic_cmd.py '/createknowledge Title :: body'")
print(json.dumps(snmo.SynapticAutomationEngine().handle_command(" ".join(sys.argv[1:])), indent=2, default=str))
