"""Write questions/eval_v2/FREEZE.sha256 (sha256sum format, paths relative to work/).

Covers the evaluation files, the corpus manifest, the validators and the eval_v2 scripts, because the folder is
not a git repository yet. Hashes are computed over each file's canonical LF content, which equals the git blob,
so a CRLF checkout on Windows and the LF checkout in CI agree. Check with (from the repo root):

    while read -r expected path; do
      path="${path%$'\r'}"
      printf '%s  %s\n' "$(git show "HEAD:work/$path" | sha256sum | cut -d' ' -f1)" "$path"
    done < work/questions/eval_v2/FREEZE.sha256

    python scripts/eval_v2/freeze.py
"""
from __future__ import annotations

import hashlib
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
FILES = (["questions/eval_v2/" + n for n in ("master.json", "dev.json", "test.json", "smoke.json", "split_manifest.json")]
         + ["corpus/manifest.csv", "tools/schema.py", "tools/manifest.py", "tools/textutil.py"]
         + sorted(p.relative_to(BASE).as_posix() for p in (BASE / "scripts" / "eval_v2").glob("*.py")))


def canonical_lf(content: bytes) -> bytes:
    """LF-normalized bytes, matching how git stores the file as a blob."""
    return content.replace(b"\r\n", b"\n")


def main() -> int:
    lines = [f"{hashlib.sha256(canonical_lf((BASE / f).read_bytes())).hexdigest()}  {f}" for f in FILES]
    (BASE / "questions" / "eval_v2" / "FREEZE.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
