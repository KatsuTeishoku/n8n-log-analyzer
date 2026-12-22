#!/usr/bin/env python3
"""
Build clean GitHub-ready release archive /workspace/n8n-log-analyzer.zip (excludes .git, .env, caches).
"""
import os
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = "/workspace/n8n-log-analyzer.zip"
SKIP_DIRS = {".git", "__pycache__", ".generated"}
SKIP_FILES = {".env"}

count = 0
with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for fn in sorted(filenames):
            if fn in SKIP_FILES or fn.endswith(".pyc"):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT)
            zf.write(full, os.path.join("n8n-log-analyzer", rel))
            count += 1

print(f"Built {OUT}: {count} files, {os.path.getsize(OUT):,} bytes")
