#!/usr/bin/env python3
"""Push screenshots and localized metadata to App Store Connect.

Usage:
  python3 asc_push.py status --app <apple id>
  python3 asc_push.py push --app <apple id> --shots <dir> [--meta metadata.json] [locale ...]

  --shots   folder holding one sub-folder per screenshot set, each with 01.png, 02.png ... (popout_render.py's --out)
  --meta    optional metadata.json: {"en-US": {"screenshots": "en-US", "name": ..., "subtitle": ..., "description": ...,
            "keywords": ..., "promotionalText": ..., "whatsNew": ...}, ...}. The text fields are sent only when "name"
            is present. Without --meta, each sub-folder of --shots named like a locale (en-US, es-MX ...) is uploaded
            to that locale, screenshots only.

The existing screenshots of each set are deleted before the new ones upload (Apple caps a set at 10). If an upload
fails partway, fix the cause and run push again for that locale.

Targets the app's editable version (Prepare for Submission and similar). Replaces each locale's 6.9" iPhone
screenshot set. Credentials: ~/.appstoreconnect/config.json = {"issuer_id": "...", "key_id": "..."} with the key at
~/.appstoreconnect/private_keys/AuthKey_<key_id>.p8 (App Manager role), or the env vars ASC_ISSUER_ID, ASC_KEY_ID and
ASC_KEY_PATH. Needs: pip install pyjwt cryptography requests
"""
import argparse, hashlib, json, os, sys, time
import jwt, requests

API = "https://api.appstoreconnect.apple.com/v1"
SHOT_TYPE = "APP_IPHONE_67"  # the 6.9"/6.7" slot; accepts 1320x2868
EDITABLE = {"PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED",
            "METADATA_REJECTED", "WAITING_FOR_REVIEW", "INVALID_BINARY"}
APP_ID = None
_tok = {"t": None, "exp": 0}


def credentials():
    cfg_path = os.path.expanduser("~/.appstoreconnect/config.json")
    cfg = json.load(open(cfg_path)) if os.path.exists(cfg_path) else {}
    issuer = os.environ.get("ASC_ISSUER_ID") or cfg.get("issuer_id")
    key_id = os.environ.get("ASC_KEY_ID") or cfg.get("key_id")
    if not (issuer and key_id):
        sys.exit("Missing credentials: create ~/.appstoreconnect/config.json or set ASC_ISSUER_ID and ASC_KEY_ID.")
    key_path = os.environ.get("ASC_KEY_PATH") or cfg.get("key_path") or os.path.expanduser(
        f"~/.appstoreconnect/private_keys/AuthKey_{key_id}.p8")
    if not os.path.exists(key_path):
        sys.exit(f"API key file not found: {key_path}")
    return issuer, key_id, key_path


def token():
    if time.time() > _tok["exp"] - 60:
        issuer, key_id, key_path = credentials()
        exp = int(time.time()) + 1100
        _tok["t"] = jwt.encode({"iss": issuer, "exp": exp, "aud": "appstoreconnect-v1"},
                               open(key_path).read(), algorithm="ES256",
                               headers={"kid": key_id, "typ": "JWT"})
        _tok["exp"] = exp
    return _tok["t"]


def call(method, path, **kw):
    url = path if path.startswith("http") else API + path
    for attempt in range(5):
        try:
            r = requests.request(method, url, headers={"Authorization": f"Bearer {token()}"},
                                 timeout=60, **kw)
        except requests.exceptions.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
            continue
        if r.status_code in (429, 500, 502, 503, 504) and attempt < 4:
            time.sleep(int(r.headers.get("Retry-After", 2 ** attempt)))
            continue
        break
    if r.status_code >= 400:
        raise SystemExit(f"{method} {path} -> {r.status_code}\n{r.text[:1500]}")
    return r.json() if r.content else {}


def editable_version():
    vs = call("GET", f"/apps/{APP_ID}/appStoreVersions",
              params={"filter[platform]": "IOS", "limit": 10})["data"]
    for v in vs:
        if v["attributes"]["appStoreState"] in EDITABLE:
            return v
    raise SystemExit("No editable iOS version: " +
                     ", ".join(f'{v["attributes"]["versionString"]}={v["attributes"]["appStoreState"]}' for v in vs))


def editable_appinfo():
    infos = call("GET", f"/apps/{APP_ID}/appInfos")["data"]
    for i in infos:
        if i["attributes"].get("appStoreState") in EDITABLE or i["attributes"].get("state") in (
                "PREPARE_FOR_SUBMISSION", "WAITING_FOR_REVIEW", "REJECTED", "DEVELOPER_REJECTED"):
            return i
    return infos[0]


def status():
    v = editable_version()
    print("version", v["attributes"]["versionString"], v["attributes"]["appStoreState"], v["id"])
    for l in call("GET", f'/appStoreVersions/{v["id"]}/appStoreVersionLocalizations')["data"]:
        a = l["attributes"]
        sets = call("GET", f'/appStoreVersionLocalizations/{l["id"]}/appScreenshotSets')["data"]
        shots = {s["attributes"]["screenshotDisplayType"]:
                 len(call("GET", f'/appScreenshotSets/{s["id"]}/appScreenshots')["data"]) for s in sets}
        print(f'  {a["locale"]}: kw={a.get("keywords")!r} whatsNew={bool(a.get("whatsNew"))} '
              f'support={a.get("supportUrl")} shots={shots}')
    info = editable_appinfo()
    print("appInfo", info["id"], info["attributes"])
    for l in call("GET", f'/appInfos/{info["id"]}/appInfoLocalizations')["data"]:
        a = l["attributes"]
        print(f'  {a["locale"]}: name={a["name"]!r} subtitle={a.get("subtitle")!r} privacy={a.get("privacyPolicyUrl")}')


def upload_shots(loc_id, folder):
    files = sorted(f for f in os.listdir(folder) if f.endswith(".png") and f[:2].isdigit())
    if not files:
        raise SystemExit(f"No 01.png, 02.png ... in {folder}")
    sets = call("GET", f"/appStoreVersionLocalizations/{loc_id}/appScreenshotSets")["data"]
    s = next((x for x in sets if x["attributes"]["screenshotDisplayType"] == SHOT_TYPE), None)
    if s:
        for old in call("GET", f'/appScreenshotSets/{s["id"]}/appScreenshots')["data"]:
            call("DELETE", f'/appScreenshots/{old["id"]}')
    else:
        s = call("POST", "/appScreenshotSets", json={"data": {
            "type": "appScreenshotSets", "attributes": {"screenshotDisplayType": SHOT_TYPE},
            "relationships": {"appStoreVersionLocalization": {
                "data": {"type": "appStoreVersionLocalizations", "id": loc_id}}}}})["data"]
    ids = []
    for f in files:
        data = open(os.path.join(folder, f), "rb").read()
        shot = call("POST", "/appScreenshots", json={"data": {
            "type": "appScreenshots",
            "attributes": {"fileName": f"{os.path.basename(folder)}-{f}", "fileSize": len(data)},
            "relationships": {"appScreenshotSet": {"data": {"type": "appScreenshotSets", "id": s["id"]}}}}})["data"]
        for op in shot["attributes"]["uploadOperations"]:
            part = data[op["offset"]:op["offset"] + op["length"]]
            h = {x["name"]: x["value"] for x in op.get("requestHeaders", [])}
            r = requests.request(op["method"], op["url"], headers=h, data=part, timeout=120)
            if r.status_code >= 400:
                raise SystemExit(f"upload part failed {r.status_code} {r.text[:300]}")
        call("PATCH", f'/appScreenshots/{shot["id"]}', json={"data": {
            "type": "appScreenshots", "id": shot["id"],
            "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})
        ids.append(shot["id"])
        print(f"    uploaded {f}")
    call("PATCH", f'/appScreenshotSets/{s["id"]}/relationships/appScreenshots',
         json={"data": [{"type": "appScreenshots", "id": i} for i in ids]})
    return ids


def push(meta, shots_dir, locales):
    v = editable_version()
    vlocs = {l["attributes"]["locale"]: l for l in
             call("GET", f'/appStoreVersions/{v["id"]}/appStoreVersionLocalizations')["data"]}
    base = vlocs.get("en-US", next(iter(vlocs.values())))["attributes"]
    info = editable_appinfo()
    ilocs = {l["attributes"]["locale"]: l for l in
             call("GET", f'/appInfos/{info["id"]}/appInfoLocalizations')["data"]}
    privacy = next(iter(ilocs.values()))["attributes"].get("privacyPolicyUrl") if ilocs else None
    for loc in locales:
        m = meta[loc]
        print(loc)
        if "name" in m:
            iattrs = {"name": m["name"], "subtitle": m.get("subtitle"), "privacyPolicyUrl": privacy}
            if loc in ilocs:
                call("PATCH", f'/appInfoLocalizations/{ilocs[loc]["id"]}', json={"data": {
                    "type": "appInfoLocalizations", "id": ilocs[loc]["id"], "attributes": iattrs}})
            else:
                call("POST", "/appInfoLocalizations", json={"data": {
                    "type": "appInfoLocalizations", "attributes": {"locale": loc, **iattrs},
                    "relationships": {"appInfo": {"data": {"type": "appInfos", "id": info["id"]}}}}})
            print("  name/subtitle set")
            # creating an appInfoLocalization auto-creates the version localization
            vlocs = {l["attributes"]["locale"]: l for l in
                     call("GET", f'/appStoreVersions/{v["id"]}/appStoreVersionLocalizations')["data"]}
            vattrs = {k: m[k] for k in ("description", "keywords", "promotionalText", "whatsNew") if k in m}
            vattrs["supportUrl"] = base.get("supportUrl")
            if base.get("marketingUrl"):
                vattrs["marketingUrl"] = base["marketingUrl"]
            if loc in vlocs:
                call("PATCH", f'/appStoreVersionLocalizations/{vlocs[loc]["id"]}', json={"data": {
                    "type": "appStoreVersionLocalizations", "id": vlocs[loc]["id"], "attributes": vattrs}})
            else:
                vlocs[loc] = call("POST", "/appStoreVersionLocalizations", json={"data": {
                    "type": "appStoreVersionLocalizations", "attributes": {"locale": loc, **vattrs},
                    "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": v["id"]}}}}})["data"]
            print("  description/keywords/whatsNew set")
        if loc not in vlocs:
            raise SystemExit(f"{loc} has no version localization; add \"name\" to its metadata to create it")
        upload_shots(vlocs[loc]["id"], os.path.join(shots_dir, m.get("screenshots", loc)))


def main():
    global APP_ID
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["status", "push"])
    ap.add_argument("--app", required=True, help="the app's Apple ID (the number in its App Store Connect URL)")
    ap.add_argument("--shots", help="folder with one sub-folder of 01.png ... per screenshot set")
    ap.add_argument("--meta")
    ap.add_argument("locales", nargs="*")
    a = ap.parse_args()
    APP_ID = a.app
    if a.cmd == "status":
        status()
        return
    if not a.shots:
        ap.error("push needs --shots")
    if a.meta:
        meta = json.load(open(a.meta, encoding="utf-8"))
    else:
        meta = {d: {"screenshots": d} for d in sorted(os.listdir(a.shots))
                if os.path.isdir(os.path.join(a.shots, d)) and len(d) >= 2 and d[:2].isalpha()}
    locales = a.locales or [k for k in meta if not k.startswith("_")]
    unknown = [l for l in locales if l not in meta]
    if unknown:
        sys.exit(f"No screenshots or metadata for: {', '.join(unknown)}")
    push(meta, a.shots, locales)


if __name__ == "__main__":
    main()
