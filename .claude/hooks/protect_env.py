"""PreToolUse hook: keep secret values in .env files out of the model's context.

Three jobs, one file:

1. Block: any tool call that would read or write a .env file (except
   .env.example) or dump the process environment is denied. When a file tool
   targets a .env file, the deny reason lists the variable NAMES, never values.
2. Mask: every Bash/PowerShell command is rewritten to pipe its output (stdout
   and stderr) through `--mask`, which replaces secret values with <KEY_NAME>.
   This covers scripts that load .env themselves and then log or crash with a
   key in the message.
3. View: the one sanctioned way to look inside a .env file:
       python .claude/hooks/protect_env.py --view .env
   It prints every key; non-secret config values in full (see is_visible), and
   for the rest only a fingerprint: set/empty, length, known format prefix and
   a short sha256 -- enough to debug "is the key set / is it the same key".
"""

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote

SCRIPT = Path(__file__).resolve()
PROJECT_DIR = Path(os.environ.get("CLAUDE_PROJECT_DIR") or SCRIPT.parents[2])
ENV_DIRS = (".", "api", "web")  # where .env files live in this repo

# A path token ".env" or ".env.<suffix>" that starts a word (so "process.env" and
# "os.environ" don't match). Group 1 is the suffix, e.g. ".local".
ENV_TOKEN = re.compile(r"""(?:^|[\s"'`/\\=:(<>|;,])\.env((?:\.[\w-]+)*)(?![\w-])""")
ENV_DUMP = re.compile(
    r"""(?ix)
    \bprintenv\b
    | (?:^|[;&|(]\s*)env\s*(?:$|[;&|)])                 # bare `env`
    | \b(?:get-childitem|gci|ls|dir)\s+env:              # PowerShell env: drive
    | \[(?:system\.)?environment\]::getenvironmentvariables
    """
)
ALLOWED_SUFFIXES = {".example"}
ENTRY = re.compile(r"""^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$""")

# View: values are shown only for keys under these prefixes whose name does not
# look like a credential. Public client keys (anon/publishable) are shown.
VISIBLE_PREFIXES = ("EVAL_", "QDRANT_", "SUPABASE_")
ALWAYS_HIDDEN = {"OPENAI_API_KEY", "DEEPSEEK_API_KEY"}
SECRET_NAME = re.compile(r"KEY|SECRET|PASSWORD|PASSWD|TOKEN|JWT")
PUBLIC_KEY_SUFFIXES = ("_ANON_KEY", "_PUBLISHABLE_KEY")
FORMAT_PREFIXES = ("sk-proj-", "sk-ant-", "sb_secret_", "sb_publishable_", "sk-", "eyJ", "pk_")
CRED_URL = re.compile(r"^([a-z][\w+.-]*://[^:/@\s]+:)([^@\s]+)(@.*)$", re.I)
MIN_MASK_LEN = 8  # shorter values would mangle ordinary output

VIEW_CMD = re.compile(
    r"""\s*python3?\s+"?(?:[\w:./\\-]*[/\\])?\.claude[/\\]hooks[/\\]protect_env\.py"?"""
    r"""\s+--view\s+"?(?:[\w:./\\-]*[/\\])?\.env[\w.-]*"?\s*"""
)
MASK_ARG = "--mask"


# --- .env parsing ---------------------------------------------------------------

def read_entries(path: Path) -> list[tuple[str, str]]:
    entries = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = ENTRY.match(line)
        if m:
            name, value = m.groups()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            entries.append((name, value))
    return entries


def project_env_files() -> list[Path]:
    files = []
    for d in ENV_DIRS:
        for f in sorted((PROJECT_DIR / d).glob(".env*")):
            if f.is_file() and f.name[len(".env"):] not in ALLOWED_SUFFIXES:
                files.append(f)
    return files


def is_visible(name: str) -> bool:
    name = name.upper()
    if name in ALWAYS_HIDDEN or not name.startswith(VISIBLE_PREFIXES):
        return False
    return name.endswith(PUBLIC_KEY_SUFFIXES) or not SECRET_NAME.search(name)


def is_secret(name: str) -> bool:
    name = name.upper()
    return name in ALWAYS_HIDDEN or (
        bool(SECRET_NAME.search(name)) and not name.endswith(PUBLIC_KEY_SUFFIXES)
    )


# --- view -----------------------------------------------------------------------

def describe(value: str) -> str:
    if not value:
        return "<empty>"
    url = CRED_URL.match(value)
    if url:
        return f"{url.group(1)}<hidden>{url.group(3)}"
    prefix = next((p for p in FORMAT_PREFIXES if value.startswith(p)), "")
    starts = f", starts {prefix}" if prefix else ""
    digest = hashlib.sha256(value.encode()).hexdigest()[:8]
    return f"<hidden: set, len {len(value)}{starts}, sha256 {digest}>"


def view(path: str) -> None:
    for name, value in read_entries(Path(path)):
        print(f"{name}={value if is_visible(name) else describe(value)}")


# --- mask -----------------------------------------------------------------------

def secret_values() -> list[tuple[str, str]]:
    """(value, name) pairs to mask, longest value first."""
    pairs: dict[str, str] = {}

    def add(name: str, value: str) -> None:
        url = CRED_URL.match(value)
        if url:
            for pw in {url.group(2), unquote(url.group(2))}:
                if len(pw) >= MIN_MASK_LEN:
                    pairs.setdefault(pw, f"{name}:password")
        if (is_secret(name) or url) and len(value) >= MIN_MASK_LEN:
            pairs.setdefault(value, name)

    for f in project_env_files():
        try:
            for name, value in read_entries(f):
                add(name, value)
        except OSError:
            pass
    for name, value in os.environ.items():
        add(name, value)
    return sorted(pairs.items(), key=lambda p: -len(p[0]))


def mask() -> None:
    secrets = secret_values()
    out = sys.stdout.buffer
    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", errors="replace")
        for value, name in secrets:
            if value in line:
                line = line.replace(value, f"<{name}>")
        out.write(line.encode("utf-8"))
        out.flush()


def wrap(tool: str, cmd: str) -> str:
    masker = f'python "{SCRIPT.as_posix()}" {MASK_ARG}'
    if tool == "Bash":
        # Newline before "}" so a trailing comment or heredoc can't swallow it.
        return f"set -o pipefail; {{ {cmd}\n}} 2>&1 | {masker}"
    # PowerShell: keep UTF-8 through the pipe and preserve the native exit code.
    return (
        "[Console]::OutputEncoding = $OutputEncoding = [Text.UTF8Encoding]::new($false); "
        f"$global:__rc = 0; & {{ {cmd}\n; $global:__rc = $LASTEXITCODE }} 2>&1 "
        f'| ForEach-Object {{ "$_" }} | {masker}; exit $global:__rc'
    )


# --- hook -----------------------------------------------------------------------

def emit(output: dict) -> None:
    json.dump({"hookSpecificOutput": {"hookEventName": "PreToolUse", **output}}, sys.stdout)
    sys.exit(0)


def deny(reason: str) -> None:
    emit({"permissionDecision": "deny", "permissionDecisionReason": reason})


def key_names(path: str) -> str:
    try:
        names = [name for name, _ in read_entries(Path(path))]
    except OSError:
        return ""
    return f" Keys defined there (names only): {', '.join(names)}." if names else ""


def main() -> None:
    data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    tool = data.get("tool_name", "")
    inp = data.get("tool_input") or {}
    hint = (
        " To inspect keys safely run: python .claude/hooks/protect_env.py --view <path-to-.env>"
        " (all keys; non-secret values in full, secrets as length + sha256 fingerprint)."
        " Never print secret values."
    )

    if tool in ("Bash", "PowerShell"):
        cmd = inp.get("command", "")
        if not VIEW_CMD.fullmatch(cmd):
            if is_secret_env(cmd):
                deny("Blocked: command touches a .env file (secrets)." + hint)
            if ENV_DUMP.search(cmd):
                deny("Blocked: command dumps the process environment (secrets)." + hint)
        if MASK_ARG in cmd and SCRIPT.name in cmd:
            return  # already wrapped
        emit({"updatedInput": {**inp, "command": wrap(tool, cmd)}})

    # File tools: Read, Edit, Write, NotebookEdit (file_path / notebook_path), Grep (path, glob).
    for field in ("file_path", "notebook_path", "path", "glob"):
        value = inp.get(field)
        if isinstance(value, str) and is_secret_env(" " + value):
            names = key_names(value) if field != "glob" else ""
            deny(f"Blocked: {tool} on a .env file (secrets).{names}{hint}")


def is_secret_env(text: str) -> bool:
    return any(m.group(1) not in ALLOWED_SUFFIXES for m in ENV_TOKEN.finditer(text))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--view":
        view(sys.argv[2])
    elif len(sys.argv) == 2 and sys.argv[1] == MASK_ARG:
        mask()
    else:
        main()
