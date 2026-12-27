#!/usr/bin/env python3
"""Fail-fast secret scanner for MosheGram repository (never prints matched secret values)."""
import os
import re
import sys

PATTERNS = [
    ("tailscale_authkey", re.compile(r"tskey-[A-Za-z0-9\-_]{12,}")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("github_pat", re.compile(r"\b(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("openai_groq_key", re.compile(r"\b(sk-[A-Za-z0-9]{20,}|gsk_[A-Za-z0-9]{20,})\b")),
    ("hardcoded_api_hash", re.compile(r'API_HASH\s*[:=]\s*["\'][0-9a-f]{32}["\']', re.I)),
    ("hardcoded_api_id", re.compile(r'API_ID\s*[:=]\s*["\']?\d{6,}["\']?', re.I)),
]
SKIP_DIRS = {".git", "__pycache__", "build", ".gradle", "node_modules"}
SKIP_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".ico", ".gif", ".apk", ".aab", ".jar", ".so"}

def scan(root):
    findings = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext in SKIP_EXTS:
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, root)
            if fn in {"secret_scan.py"}:
                continue
            try:
                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                    for lineno, line in enumerate(f, 1):
                        for name, pat in PATTERNS:
                            if pat.search(line):
                                findings.append((rel, lineno, name))
            except Exception:
                continue
    return findings

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    findings = scan(root)
    if findings:
        print(f"SECRET_SCAN_FAIL count={len(findings)}")
        for rel, ln, name in findings:
            print(f"  - {rel}:{ln} rule={name}")
        sys.exit(1)
    print("SECRET_SCAN_OK count=0")

if __name__ == "__main__":
    main()
