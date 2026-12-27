#!/usr/bin/env python3
"""Verify AndroidManifest.xml does not request forbidden broad permissions."""
import re
import sys

FORBIDDEN = [
    "android.permission.READ_CALL_LOG",
    "android.permission.REQUEST_INSTALL_PACKAGES",
    "android.permission.SYSTEM_ALERT_WINDOW",
    "android.permission.ACCESS_FINE_LOCATION",
    "android.permission.ACCESS_BACKGROUND_LOCATION",
]

def audit(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        xml = f.read()
    perms = sorted(set(re.findall(r'android:name="([^"]+permission[^"]+)"', xml)))
    blocked = [p for p in perms if p in FORBIDDEN]
    print(f"MANIFEST_PERMISSIONS_COUNT={len(perms)}")
    for p in perms:
        mark = "FORBIDDEN" if p in FORBIDDEN else "OK"
        print(f"  [{mark}] {p}")
    if blocked:
        print(f"MANIFEST_AUDIT_FAIL forbidden={blocked}")
        sys.exit(1)
    print("MANIFEST_AUDIT_OK")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: audit_manifest.py <path-to-AndroidManifest.xml>")
        sys.exit(2)
    audit(sys.argv[1])
