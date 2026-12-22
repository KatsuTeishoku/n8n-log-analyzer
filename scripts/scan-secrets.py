#!/usr/bin/env python3
"""
Secret scanner for repo directory or release .zip (0 hits required).
Usage: python3 scripts/scan-secrets.py [path_to_dir_or_zip]
"""
import os
import re
import sys
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TARGET = sys.argv[1] if len(sys.argv) > 1 else ROOT

PATTERNS = [
    ("AWS Access Key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("Private Key PEM", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("GitHub PAT", re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}")),
    ("Google API Key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("Slack Token", re.compile(r"xox[baprs]-[0-9A-Za-z-]{15,}")),
    ("Stripe Live Key", re.compile(r"sk_live_[0-9A-Za-z]{20,}")),
]

# Load real .env secrets if present to verify NONE of them leaked into repo or zip
LIVE_SECRETS = []
env_file = os.path.join(ROOT, ".env")
if os.path.exists(env_file):
    for ln in open(env_file, encoding="utf-8"):
        ln = ln.strip()
        if ln and not ln.startswith("#") and "=" in ln:
            k, v = ln.split("=", 1)
            if any(tok in k for tok in ("PASSWORD", "KEY", "TOKEN", "SECRET")) and len(v) >= 12 and "CHANGE_ME" not in v:
                LIVE_SECRETS.append((k, v))

SKIP_EXT = {".png", ".gif", ".mp4", ".pdf", ".zip", ".jpg", ".jpeg", ".woff2"}
ALLOW_SYNTHETIC_FILES = {"mock/mock_hub.py", "scripts/load-test.py", "scripts/verify.sh", "scripts/windows/verify.ps1", "scripts/windows/send-sample-logs.ps1"}


def scan_text(rel_path: str, text: str, hits: list):
    norm = rel_path.replace("\\", "/").lstrip("./")
    for k, val in LIVE_SECRETS:
        if val in text:
            hits.append(f"{norm}: LIVE .env secret {k} leaked!")
    if norm in ALLOW_SYNTHETIC_FILES:
        return
    for name, rx in PATTERNS:
        if rx.search(text):
            hits.append(f"{norm}: matched {name}")


def main():
    hits = []
    files_scanned = 0
    if TARGET.endswith(".zip") and os.path.isfile(TARGET):
        with zipfile.ZipFile(TARGET, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                if os.path.basename(info.filename) == ".env":
                    hits.append(f"{info.filename}: .env file must NOT be in release zip!")
                    continue
                if os.path.splitext(info.filename)[1].lower() in SKIP_EXT:
                    continue
                files_scanned += 1
                raw = zf.read(info.filename).decode("utf-8", errors="ignore")
                # Strip leading folder prefix in zip
                rel = info.filename.split("/", 1)[1] if "/" in info.filename else info.filename
                scan_text(rel, raw, hits)
    else:
        for dirpath, dirnames, filenames in os.walk(TARGET):
            dirnames[:] = [d for d in dirnames if d not in (".git", "__pycache__", ".generated")]
            for fn in filenames:
                if fn == ".env":
                    continue
                if os.path.splitext(fn)[1].lower() in SKIP_EXT:
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, TARGET)
                files_scanned += 1
                raw = open(full, encoding="utf-8", errors="ignore").read()
                scan_text(rel, raw, hits)

    print(f"Secret scan target : {TARGET}")
    print(f"Files scanned      : {files_scanned}")
    print(f"Hits               : {len(hits)}")
    for h in hits:
        print("  [HIT]", h)
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
