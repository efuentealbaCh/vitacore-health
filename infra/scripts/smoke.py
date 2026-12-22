#!/usr/bin/env python3
"""Prueba de humo del entorno de Compose ya levantado: python infra/scripts/smoke.py [proyecto].

Un paciente ficticio inicia sesión con Authorization Code y PKCE, existen los topics de la fase 1 y el
gateway responde. Solo biblioteca estándar; no usar contra un entorno compartido.
"""
import base64
import hashlib
import html
import http.cookiejar
import json
import os
import re
import secrets
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

ISSUER = "http://localhost:8180/realms/vitacore"
CALLBACK = "http://localhost:5173/callback"
PASSWORD = os.environ.get("VITACORE_SEED_PASSWORD", "Local-only-not-for-production-1")
TOPICS = {
    "vitacore.identity.access.v1",
    "vitacore.audit.access-event.v1",
    "vitacore.audit.source-checkpoint.v1",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class LocalCookies(http.cookiejar.DefaultCookiePolicy):
    """Keycloak marca sus cookies como Secure; en local van por HTTP a localhost."""

    def return_ok_secure(self, cookie, request):
        return True


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALLA ") + name + ("  " + str(detail) if detail and not ok else ""))
    if not ok:
        sys.exit(1)


def login():
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar(LocalCookies())), NoRedirect())

    def fetch(url, data=None):
        body = urllib.parse.urlencode(data).encode() if data else None
        try:
            with opener.open(url, body, timeout=30) as response:
                return response.headers.get("Location"), response.read().decode()
        except urllib.error.HTTPError as error:
            return error.headers.get("Location"), error.read().decode()

    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    query = urllib.parse.urlencode({
        "client_id": "vitacore-web", "redirect_uri": CALLBACK, "response_type": "code", "scope": "openid",
        "code_challenge": challenge, "code_challenge_method": "S256"})
    _, page = fetch(ISSUER + "/protocol/openid-connect/auth?" + query)
    form = re.search(r'<form[^>]*id="kc-form-login"[^>]*action="([^"]+)"', page)
    check("formulario de inicio de sesión", form is not None)
    location, _ = fetch(html.unescape(form.group(1)),
                        {"username": "paciente@vitacore.example", "password": PASSWORD})
    code = urllib.parse.parse_qs(urllib.parse.urlsplit(location or "").query).get("code")
    check("código de autorización", code is not None, location)
    _, body = fetch(ISSUER + "/protocol/openid-connect/token", {
        "grant_type": "authorization_code", "client_id": "vitacore-web", "code": code[0],
        "redirect_uri": CALLBACK, "code_verifier": verifier})
    payload = json.loads(body)["access_token"].split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    audience = claims["aud"] if isinstance(claims["aud"], list) else [claims["aud"]]
    check("token del paciente", claims["iss"] == ISSUER and claims["acr"] == "1" and "vitacore-api" in audience,
          (claims.get("iss"), claims.get("acr"), audience))


def topics(project):
    command = ["docker", "compose", "-p", project, "exec", "-T", "kafka", "/opt/kafka/bin/kafka-topics.sh",
               "--bootstrap-server", "kafka:9092", "--list"]
    listed = set(subprocess.run(command, check=True, capture_output=True, text=True).stdout.split())
    expected = TOPICS | {topic + ".dlt" for topic in TOPICS}
    check("topics de la fase 1", expected <= listed, sorted(expected - listed))


def gateway():
    # En la fase 1 aún no hay rutas: basta con que conteste.
    try:
        with urllib.request.urlopen("http://127.0.0.1:8080/", timeout=10) as response:
            status = response.status
    except urllib.error.HTTPError as error:
        status = error.code
    check("el gateway responde", status < 500, status)


if __name__ == "__main__":
    login()
    topics(sys.argv[1] if len(sys.argv) > 1 else "vitacore")
    gateway()
