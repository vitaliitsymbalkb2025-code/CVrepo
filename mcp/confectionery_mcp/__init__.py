"""MCP server for the confectionery stock system.

It reuses the agent's tool layer (validated functions + REST client) instead of duplicating it:
the agent package lives in ../agent and is put on sys.path here (same trick as in bot/).
"""
import sys
from pathlib import Path

_AGENT_DIR = Path(__file__).resolve().parents[2] / "agent"
if _AGENT_DIR.is_dir() and str(_AGENT_DIR) not in sys.path:
    sys.path.insert(0, str(_AGENT_DIR))
