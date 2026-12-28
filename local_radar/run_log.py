"""Small, local-only timestamped GUI scan log; no database or network dependency."""
from datetime import datetime
from pathlib import Path
from threading import Lock
from uuid import uuid4


class ScanRunLog:
    def __init__(self, folder="output/scan-logs"):
        root = Path(folder)
        root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
        self.path = root / (f"scan-{stamp}-{uuid4().hex[:12]}.log")
        self.lock = Lock()
        self.failed = False
        with self.path.open("x", encoding="utf-8") as out:
            out.write("")

    def write(self, message):
        """True on success; False on first failure; None if already failed."""
        with self.lock:
            if self.failed:
                return None
            stamp = datetime.now().astimezone().isoformat(timespec="seconds")
            # Preserve one physical record per event, even for multi-line input.
            line = str(message).replace("\\", "\\\\").replace("\r", "\\r").replace("\n", "\\n")
            try:
                with self.path.open("a", encoding="utf-8") as out:
                    out.write(f"[{stamp}] {line}\n")
            except OSError:
                self.failed = True
                return False
            return True
