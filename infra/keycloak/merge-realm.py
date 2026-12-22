#!/usr/bin/env python3
"""Merge a realm overlay over the base realm: python merge-realm.py BASE OVERLAY OUT.

Dicts are merged recursively, `clients` are matched by clientId, `users` are appended, and any other list in the
overlay replaces the base one. Standard library only.
"""
import json
import sys


def merge(base, over):
    out = dict(base)
    for key, value in over.items():
        if key == "clients" and isinstance(value, list):
            by_id = {c["clientId"]: c for c in out.get("clients", [])}
            for c in value:
                by_id[c["clientId"]] = merge(by_id.get(c["clientId"], {}), c)
            out["clients"] = list(by_id.values())
        elif key == "users" and isinstance(value, list):
            out["users"] = list(out.get("users", [])) + value
        elif isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = merge(out[key], value)
        else:
            out[key] = value
    return out


def main(argv):
    if len(argv) != 4:
        sys.exit("uso: merge-realm.py BASE OVERLAY OUT")
    with open(argv[1], encoding="utf-8") as f:
        base = json.load(f)
    with open(argv[2], encoding="utf-8") as f:
        overlay = json.load(f)
    with open(argv[3], "w", encoding="utf-8", newline="\n") as f:
        json.dump(merge(base, overlay), f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main(sys.argv)
