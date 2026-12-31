#!/usr/bin/env python3
"""Print which of the given names `c2a apps list -f json` or `c2a llm list -f json` shows.

    c2a apps list -f json 2>&1 | listed_apps.py first-abc day2-abc
    c2a llm list -f json 2>&1 | listed_apps.py gw-abc

Exits 3 when the list couldn't be read. c2a's exit code doesn't say so: up to
0.8.0 it ends with 0 and prints "No applications found" also after an error.
"""
import json
import re
import sys


def listed(text: str, names: list[str]) -> list[str]:
    try:
        data = json.JSONDecoder(strict=False).decode(text)
    except ValueError:
        # With no apps c2a prints a sentence, not []. After an error it prints
        # the error first, so nothing but that sentence may be there.
        if text.replace("\N{MOBILE PHONE}", "").strip().rstrip(".") == "No applications found":
            return []
        raise
    if not isinstance(data, list):
        raise ValueError("not a list of apps")
    found = set()
    for row in data:
        if row.get("serviceType"):  # an LLM instance
            found.add(row.get("name"))
            continue
        meta = row.get("metadata") or {}
        # Without a display name, the app's name is in <digits>-<app>-image.
        found.add(meta.get("displayName")
                  or re.sub(r"^\d+-|-image$", "", str(meta.get("name") or "")))
    return sorted(found.intersection(names))


if __name__ == "__main__":
    try:
        print("\n".join(listed(sys.stdin.read(), sys.argv[1:])))
    except (ValueError, AttributeError):
        sys.exit(3)
