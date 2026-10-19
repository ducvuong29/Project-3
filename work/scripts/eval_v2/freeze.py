"""Write questions/eval_v2/FREEZE.sha256 (sha256sum format, paths relative to work/).

Covers the evaluation files, the corpus manifest, the validators and the eval_v2 scripts, because the folder is
not a git repository yet. Check later with:  cd F:/RAG/work && sha256sum -c questions/eval_v2/FREEZE.sha256

    python scripts/eval_v2/freeze.py
"""
from __future__ import annotations

import hashlib
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
FILES = (["questions/eval_v2/" + n for n in ("master.json", "dev.json", "test.json", "smoke.json", "split_manifest.json")]
         + ["corpus/manifest.csv", "tools/schema.py", "tools/manifest.py", "tools/textutil.py"]
         + sorted(p.relative_to(BASE).as_posix() for p in (BASE / "scripts" / "eval_v2").glob("*.py")))


def main() -> int:
    lines = [f"{hashlib.sha256((BASE / f).read_bytes()).hexdigest()}  {f}" for f in FILES]
    (BASE / "questions" / "eval_v2" / "FREEZE.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
