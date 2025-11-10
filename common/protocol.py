# common/protocol.py
import json
import time
from typing import Dict, Any, Optional

def create_message(
    msg_type: str,
    action: str,
    data: Optional[Dict[str, Any]] = None,
    client_id: str = "",
    timestamp: Optional[float] = None
) -> str:
    msg = {
        "type": msg_type.upper(),
        "action": action.upper(),
        "data": data or {},
        "client_id": client_id,
        "timestamp": timestamp or time.time()
    }
    return json.dumps(msg, ensure_ascii=False) + "\n"


def parse_message(raw_line: str) -> Dict[str, Any]:
    try:
        return json.loads(raw_line.strip())
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON: {e}")