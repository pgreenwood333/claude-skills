"""Read-only App Store Connect API helpers for preflight.py. It only sends GET requests.

Credentials, never stored in this file: ~/.appstoreconnect/config.json =
  {"issuer_id": "...", "key_id": "..."}  (optional "key_path")
with the key at ~/.appstoreconnect/private_keys/AuthKey_<key_id>.p8, or the env vars ASC_ISSUER_ID, ASC_KEY_ID and
ASC_KEY_PATH. Create the key in App Store Connect > Users and Access > Integrations; any role that can read the app
works. Needs: pip install pyjwt cryptography requests
"""
import json, os, sys, time

import jwt
import requests

API = "https://api.appstoreconnect.apple.com"
EDITABLE = ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED",
            "WAITING_FOR_REVIEW", "INVALID_BINARY")
_tok = {}


def creds():
    cfg = {}
    p = os.path.expanduser("~/.appstoreconnect/config.json")
    if os.path.exists(p):
        cfg = json.load(open(p))
    issuer = os.environ.get("ASC_ISSUER_ID") or cfg.get("issuer_id")
    kid = os.environ.get("ASC_KEY_ID") or cfg.get("key_id")
    path = os.environ.get("ASC_KEY_PATH") or cfg.get("key_path") or \
        os.path.expanduser(f"~/.appstoreconnect/private_keys/AuthKey_{kid}.p8")
    if not (issuer and kid and os.path.exists(path)):
        sys.exit("Missing App Store Connect credentials: create ~/.appstoreconnect/config.json with issuer_id and "
                 "key_id (key file in ~/.appstoreconnect/private_keys/), or set ASC_ISSUER_ID, ASC_KEY_ID, ASC_KEY_PATH.")
    return issuer, kid, open(path).read()


def token():
    if _tok.get("exp", 0) - 60 < time.time():
        issuer, kid, key = creds()
        exp = int(time.time()) + 1100
        _tok["t"] = jwt.encode({"iss": issuer, "exp": exp, "aud": "appstoreconnect-v1"}, key,
                               algorithm="ES256", headers={"kid": kid, "typ": "JWT"})
        _tok["exp"] = exp
    return _tok["t"]


def get(path, **params):
    url = path if path.startswith("http") else API + path
    for attempt in range(8):
        r = requests.get(url, params=params or None, timeout=60, headers={"Authorization": f"Bearer {token()}"})
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(5 * (attempt + 1) if r.status_code == 429 else 2 + attempt * 3)
            continue
        break
    if r.status_code != 200:
        try:
            detail = "; ".join(f"{e.get('title')}: {e.get('detail')}" for e in r.json().get("errors", []))
        except ValueError:
            detail = r.text[:300]
        raise RuntimeError(f"GET {path} -> {r.status_code}: {detail}")
    return r.json() if r.content else {}


def get_all(path, **params):
    params.setdefault("limit", 200)
    out, d = [], get(path, **params)
    while True:
        out += d.get("data", [])
        nxt = (d.get("links") or {}).get("next")
        if not nxt:
            return out
        d = get(nxt)


def find_app(q):
    """q = numeric Apple ID, bundle ID, or a unique part of the app name."""
    apps = get_all("/v1/apps", **{"fields[apps]": "name,bundleId,sku"})
    for a in apps:
        if q in (a["id"], a["attributes"]["bundleId"]):
            return a
    hits = [a for a in apps if q.lower() in a["attributes"]["name"].lower()]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"App '{q}' matched {len(hits)} apps: " + ", ".join(a["attributes"]["name"] for a in hits or apps))


def versions(app_id):
    return get_all(f"/v1/apps/{app_id}/appStoreVersions", **{"filter[platform]": "IOS"})


def find_version(app_id, version=None):
    vs = versions(app_id)
    if version:
        for v in vs:
            if v["attributes"]["versionString"] == version:
                return v
        sys.exit(f"No iOS version {version}. Versions: " + ", ".join(v["attributes"]["versionString"] for v in vs))
    for v in vs:
        if v["attributes"]["appStoreState"] in EDITABLE:
            return v
    sys.exit("No version in progress; pass --version to check a specific one.")


def app_info(app_id):
    """The app info being edited; the live one if nothing is in progress."""
    infos = get_all(f"/v1/apps/{app_id}/appInfos")
    live = {"READY_FOR_DISTRIBUTION", "READY_FOR_SALE"}
    for i in infos:
        at = i["attributes"]
        if at.get("appStoreState") not in live and at.get("state") not in live:
            return i
    return infos[0]
