#!/usr/bin/env python3
"""Fail if the base realm contains anything that belongs to the local overlay: python check-realm.py [BASE].

Run it in CI on every change to infra/keycloak. Standard library only.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FORBIDDEN_TEXT = ["localhost", "127.0.0.1", "http://", "not-for-production", "${VITACORE_", "Local-only"]


def walk(node, path, problems):
    if isinstance(node, dict):
        for k, v in node.items():
            p = path + "." + k
            if k in ("secret", "credentials") and v not in (None, "", [], {}):
                problems.append("%s: no puede haber secretos ni credenciales en el base" % p)
            walk(v, p, problems)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            walk(v, "%s[%d]" % (path, i), problems)
    elif isinstance(node, str):
        for text in FORBIDDEN_TEXT:
            if text in node:
                problems.append("%s: contiene %r" % (path, text))


def main(argv):
    base_path = argv[1] if len(argv) > 1 else os.path.join(HERE, "vitacore-realm.json")
    with open(base_path, encoding="utf-8") as f:
        realm = json.load(f)
    problems = []
    walk(realm, "$", problems)
    if realm.get("users"):
        problems.append("$.users: el base no lleva usuarios")
    if realm.get("sslRequired") != "all":
        problems.append("$.sslRequired: debe ser 'all' en el base (el local lo baja a 'external')")
    if "jboss-logging" in realm.get("eventsListeners", []):
        problems.append("$.eventsListeners: jboss-logging registra usuario y correo en los logs")
    for c in realm.get("clients", []):
        for uri in c.get("redirectUris", []) + c.get("webOrigins", []):
            if not uri.startswith("https://") and not uri.startswith("/") and uri != "+":
                problems.append("cliente %s: redirect u origen no HTTPS: %r" % (c["clientId"], uri))
        if c["clientId"] == "vitacore-provisioner" and (c.get("enabled") or c.get("serviceAccountsEnabled")):
            problems.append("vitacore-provisioner debe estar deshabilitado en la fase 1")
        if c.get("directAccessGrantsEnabled") or c.get("implicitFlowEnabled"):
            problems.append("cliente %s: direct grant o implicit habilitado" % c["clientId"])
    for name, scope_names in [("defaultDefaultClientScopes", realm.get("defaultDefaultClientScopes", []))]:
        if {"profile", "email"} & set(scope_names):
            problems.append("%s: profile/email meten nombre y correo en los tokens" % name)
    if any(s["name"] in ("profile", "email") for s in realm.get("clientScopes", [])):
        problems.append("clientScopes: no debe existir profile ni email")

    # The overlay must merge cleanly and carry the local-only values.
    sys.path.insert(0, HERE)
    import importlib.util
    spec = importlib.util.spec_from_file_location("merge_realm", os.path.join(HERE, "merge-realm.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with open(os.path.join(HERE, "local", "vitacore-realm.local.json"), encoding="utf-8") as f:
        merged = mod.merge(realm, json.load(f))
    if not merged.get("users"):
        problems.append("overlay local: no aporta usuarios")
    web = next(c for c in merged["clients"] if c["clientId"] == "vitacore-web")
    if not web.get("redirectUris"):
        problems.append("overlay local: vitacore-web sin redirect URI")

    if problems:
        print("vitacore-realm.json (base) NO es apto para otros entornos:")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print("OK: el base no contiene valores locales y el overlay se fusiona")


if __name__ == "__main__":
    main(sys.argv)
