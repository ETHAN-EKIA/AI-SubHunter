"""
Minimal file-based debug logger for frozen exe troubleshooting.
Writes to CACHE_DIR / debug.log
"""
import sys
from config.constants import CACHE_DIR

_LOG_PATH = CACHE_DIR / "debug.log"

def debug(msg: str):
    """Append a timestamped line to debug.log."""
    from datetime import datetime
    try:
        with open(str(_LOG_PATH), "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().isoformat()}] {msg}\n")
    except Exception:
        pass  # never crash in logging
