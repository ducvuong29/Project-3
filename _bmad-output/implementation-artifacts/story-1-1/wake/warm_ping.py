"""Dev warm ping (Story 1.1) — keep Supabase dev and the Qdrant free cluster from pausing.

Free tiers pause after ~1 week without activity. This script pings both services
and logs one line per run; Windows Task Scheduler (task `RAG-Warm-Ping`) runs it
every 5 minutes. The GCP Cloud Scheduler equivalent for production is deferred to
the demo phase (runbook section 7).

Reads credentials from `story-1-1/.env.story-1-1.local` (gitignored). Exits 0 only
when every ping returns 200.
"""

import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE.parent / ".env.story-1-1.local"
LOG = HERE / "warm_ping.log"

# Pings: (env key for URL, path, env key for key, header name)
PINGS = [
    ("SUPABASE_DEV_URL", "/auth/v1/health", "SUPABASE_DEV_ANON_KEY", "apikey"),
    ("QDRANT_URL", "/collections", "QDRANT_API_KEY", "api-key"),
]


def load_env(path: Path) -> dict:
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            env[key] = value
    return env


def get(url: str, key: str | None, header: str, timeout: int = 20) -> int:
    req = urllib.request.Request(url)
    if key:
        req.add_header(header, key)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status


def main() -> int:
    env = load_env(ENV_FILE)
    ts = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    results = []
    ok = True
    for url_key, path, key_key, header in PINGS:
        try:
            status = get(f"{env[url_key]}{path}", env.get(key_key), header)
            results.append(f"{url_key.lower()}={status}")
            ok = ok and status == 200
        except Exception as exc:  # noqa: BLE001 — log any failure, keep pinging the rest
            results.append(f"{url_key.lower()}=ERR:{type(exc).__name__}")
            ok = False
    line = f"{ts} {'OK' if ok else 'FAIL'} " + " ".join(results)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
