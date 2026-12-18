#!/usr/bin/env python3
"""App Review preflight: the mechanical half of a pre-submission check for an Expo / React Native iOS app.

  python3 preflight.py project <expo project dir> [--config resolved.json]
  python3 preflight.py listing <app> [--version 1.2.0]
  python3 preflight.py listing-text <app> [--version 1.2.0] --out listing.json   (the store text, for the code audit)
  python3 preflight.py all <expo project dir> <app> [--version 1.2.0] [--config resolved.json] [--json report.json]

<app> = numeric Apple ID, bundle ID, or a unique part of the app name.

`project` reads files only. `listing` and `listing-text` only read from App Store Connect (GET requests through
asc_read.py next to this script; credentials in its header) and fetch the listing's public URLs. Nothing is written
anywhere except the optional --json report and --out file.

Each line is one of:
  FAIL    Apple is likely to reject or block submission on this. Fix it.
  WARN    A real risk or a thing that silently does not ship. Read it and decide.
  MANUAL  The script cannot see this. A person or the code audit has to confirm it.
  PASS    Checked and fine.
Exit code is 1 when anything FAILs. A clean run is not approval: the code audit in SKILL.md still has to happen.
"""
import argparse, json, os, re, sys

sys.dont_write_bytecode = True   # keep the skill folder free of __pycache__

RES = []
ORDER = {"FAIL": 0, "WARN": 1, "MANUAL": 2, "PASS": 3}


def add(level, area, msg):
    RES.append((level, area, msg))


# ------------------------------------------------------------------ project scan

SKIP_ANY = {"node_modules", ".expo", "dist", "build", ".git", "__tests__", "__mocks__", "coverage", "Pods", "vendor"}
SKIP_TOP = {"ios", "android", "website", "social", "screenshots", "reference", "docs", "assets", "patches", "store",
            "scripts"}          # skipped only at the project root; src/store etc. are still scanned
SERVER_DIRS = {"worker", "workers", "server", "backend", "functions", "supabase"}
CODE_EXT = (".ts", ".tsx", ".js", ".jsx", ".swift", ".m", ".mm", ".kt")


def load_sources(root):
    client, server = [], []
    for base, dirs, files in os.walk(root):
        rel = os.path.relpath(base, root)
        dirs[:] = [d for d in dirs if d not in SKIP_ANY and not d.startswith(".") and not (rel == "." and d in SKIP_TOP)]
        top = rel.split(os.sep)[0]
        for f in files:
            if not f.endswith(CODE_EXT) or re.search(r"\.(test|spec|d)\.", f):
                continue
            p = os.path.join(base, f)
            try:
                if os.path.getsize(p) > 600_000:
                    continue
                text = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            (server if top in SERVER_DIRS else client).append((os.path.relpath(p, root), text))
    return client, server


def hits(pattern, files, flags=0, limit=6):
    rx = re.compile(pattern, flags)
    out = []
    for path, text in files:
        for m in rx.finditer(text):
            out.append(f"{path}:{text.count(chr(10), 0, m.start()) + 1}")
            if len(out) >= limit:
                return out
            break
    return out


def where(h):
    return " (" + ", ".join(h) + ")" if h else ""


# usage-description key -> (plugin, prop) pairs whose text overrides ios.infoPlist in the built app
PLUGIN_PROPS = {
    "NSCameraUsageDescription": [("expo-camera", "cameraPermission"), ("expo-image-picker", "cameraPermission"),
                                 ("react-native-vision-camera", "cameraPermissionText")],
    "NSMicrophoneUsageDescription": [("expo-camera", "microphonePermission"), ("expo-audio", "microphonePermission"),
                                     ("expo-av", "microphonePermission"), ("expo-image-picker", "microphonePermission"),
                                     ("react-native-vision-camera", "microphonePermissionText")],
    "NSPhotoLibraryUsageDescription": [("expo-image-picker", "photosPermission"),
                                       ("expo-media-library", "photosPermission")],
    "NSPhotoLibraryAddUsageDescription": [("expo-media-library", "savePhotosPermission")],
    "NSLocationWhenInUseUsageDescription": [("expo-location", "locationWhenInUsePermission")],
    "NSLocationAlwaysAndWhenInUseUsageDescription": [("expo-location", "locationAlwaysAndWhenInUsePermission")],
    "NSLocationAlwaysUsageDescription": [("expo-location", "locationAlwaysPermission")],
    "NSMotionUsageDescription": [("expo-sensors", "motionPermission")],
    "NSContactsUsageDescription": [("expo-contacts", "contactsPermission")],
    "NSCalendarsFullAccessUsageDescription": [("expo-calendar", "calendarPermission")],
    "NSUserTrackingUsageDescription": [("expo-tracking-transparency", "userTrackingPermission")],
    "NSFaceIDUsageDescription": [("expo-local-authentication", "faceIDPermission")],
}
# (accepted keys, code signal, what it is, hard=True means a missing string crashes or is rejected)
SIGNALS = [
    (["NSCameraUsageDescription"],
     r"['\"](expo-camera|react-native-vision-camera)['\"]|launchCameraAsync|requestCameraPermissionsAsync|AVCaptureDevice",
     "camera", True),
    (["NSPhotoLibraryUsageDescription"],
     r"launchImageLibraryAsync|MediaLibrary\.(getAssetsAsync|requestPermissionsAsync)|@react-native-camera-roll",
     "reading the photo library", True),
    (["NSPhotoLibraryAddUsageDescription"], r"saveToLibraryAsync|createAssetAsync|UIImageWriteToSavedPhotosAlbum",
     "saving to Photos", True),
    (["NSPhotoLibraryAddUsageDescription"],
     r"['\"]expo-sharing['\"]|Sharing\.shareAsync|['\"]react-native-share['\"]|captureRef|UIActivityViewController",
     "the share sheet (its Save Image row crashes without this string when an image is shared)", False),
    (["NSLocationWhenInUseUsageDescription"],
     r"['\"]expo-location['\"]|react-native-geolocation|requestForegroundPermissionsAsync|CLLocationManager",
     "location", True),
    (["NSLocationAlwaysAndWhenInUseUsageDescription", "NSLocationAlwaysUsageDescription"],
     r"requestBackgroundPermissionsAsync|startLocationUpdatesAsync|startGeofencingAsync|requestAlwaysAuthorization",
     "background location", True),
    (["NSMotionUsageDescription"], r"\bPedometer\b|\bDeviceMotion\b|CMPedometer|CMMotionActivity",
     "motion and fitness", True),
    (["NSMicrophoneUsageDescription"],
     r"Audio\.Recording|useAudioRecorder|requestRecordingPermissionsAsync|recordAsync\(|AVAudioRecorder|react-native-audio-recorder-player|@react-native-voice/voice",
     "microphone", True),
    (["NSContactsUsageDescription"], r"from ['\"]expo-contacts['\"]|CNContactStore", "contacts", True),
    (["NSCalendarsFullAccessUsageDescription", "NSCalendarsUsageDescription"], r"from ['\"]expo-calendar['\"]|EKEventStore",
     "calendar", True),
    (["NSUserTrackingUsageDescription"], r"requestTrackingPermissionsAsync|ATTrackingManager", "the tracking prompt", True),
    (["NSFaceIDUsageDescription"], r"from ['\"]expo-local-authentication['\"]|LAContext", "Face ID", True),
    (["NSAlarmKitUsageDescription"], r"[Aa]larm[Kk]it", "alarms (AlarmKit)", True),
    (["NSHealthShareUsageDescription"], r"react-native-health|HKHealthStore", "Health data", True),
    (["NSBluetoothAlwaysUsageDescription"], r"react-native-ble-plx|react-native-ble-manager|CBCentralManager", "Bluetooth", True),
    (["NSSpeechRecognitionUsageDescription"], r"expo-speech-recognition|SFSpeechRecognizer", "speech recognition", True),
]
DEFAULT = object()   # stands for the generic sentence an Expo plugin adds when no text is given
SECRETS = [r"sk-ant-[A-Za-z0-9_\-]{12,}", r"sk_live_[A-Za-z0-9]{12,}", r"sk-proj-[A-Za-z0-9_\-]{12,}",
           r"\bsk_[A-Za-z0-9]{24,}", r"AKIA[0-9A-Z]{16}", r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY",
           r"xox[bp]-[A-Za-z0-9\-]{12,}", r"ghp_[A-Za-z0-9]{30,}", r"whsec_[A-Za-z0-9]{12,}"]


def plugin_map(expo):
    out = {}
    for p in expo.get("plugins") or []:
        if isinstance(p, str):
            out[p] = {}
        elif isinstance(p, list) and p:
            out[p[0]] = p[1] if len(p) > 1 and isinstance(p[1], dict) else {}
    return out


def scan_project(root, config=None):
    root = os.path.abspath(root)
    dyn = [f for f in ("app.config.js", "app.config.ts") if os.path.exists(os.path.join(root, f))]
    src = config or (os.path.join(root, "app.json") if os.path.exists(os.path.join(root, "app.json")) else None)
    raw = {}
    if src:
        try:
            raw = json.load(open(src, encoding="utf-8"))
        except (ValueError, OSError):
            add("MANUAL", "config", f"{src} could not be read as plain JSON.")
        if not isinstance(raw, dict):
            raw = {}
    expo = raw.get("expo") or raw
    if not isinstance(expo, dict):
        expo = {}
    # "resolved" = we are looking at the real Expo config, so permission and build settings can be judged from it
    resolved = bool(config) or bool(raw.get("expo")) or bool(expo.get("ios") or expo.get("plugins"))
    if not resolved:
        add("MANUAL", "config", "No resolved Expo config was found, so permission strings, plugins, the encryption flag and the "
            "privacy manifest were NOT checked. For app.config.js/ts run `npx expo config --json > resolved.json` in the project "
            "and pass `--config resolved.json`. For a bare React Native app, check ios/<App>/Info.plist by hand.")
    elif dyn and not config:
        add("WARN", "config", f"{dyn[0]} can change what app.json says. For certainty, resolve the config "
            "(`npx expo config --json > resolved.json`) and pass `--config resolved.json`.")
    ios = expo.get("ios") or {}
    plist = ios.get("infoPlist") or {}
    plugins = plugin_map(expo)
    client, server = load_sources(root)
    if not client:
        add("MANUAL", "config", "No source files found to scan under this folder.")
    cfg_files = [(f, open(os.path.join(root, f), encoding="utf-8", errors="replace").read())
                 for f in ("app.json", "eas.json") if os.path.exists(os.path.join(root, f))]

    # --- permissions
    def shipped(key):
        """What the built Info.plist will hold for `key`: (text | DEFAULT | None, plugin, prop). Mirrors Expo's rule:
        a plugin's prop wins, else ios.infoPlist, else a generic default; a prop set to false removes the key."""
        val, by = (plist[key] if isinstance(plist.get(key), str) else None), (None, None)
        for plug, prop in PLUGIN_PROPS.get(key, []):
            if plug not in plugins:
                continue
            pv = plugins[plug].get(prop)
            if pv is False:
                val, by = None, (plug, prop)
            elif isinstance(pv, str):
                val, by = pv, (plug, prop)
            elif val is None:
                val, by = DEFAULT, (plug, prop)
        return (val,) + by

    used_keys = set()
    for keys, pattern, what, hard in (SIGNALS if resolved else []):
        h = hits(pattern, client)
        if not h:
            continue
        used_keys.update(keys)
        got = [(k,) + shipped(k) for k in keys]
        if any(isinstance(g[1], str) for g in got):
            add("PASS", "permissions", f"{next(g[0] for g in got if isinstance(g[1], str))} declared for {what}.")
        elif any(g[1] is DEFAULT for g in got):
            g = next(g for g in got if g[1] is DEFAULT)
            add("WARN", "permissions", f"Code uses {what}{where(h[:2])} and only Expo's generic default text will ship for "
                f"{g[0]}. Write a specific sentence in the {g[2]} plugin's `{g[3]}` (5.1.1(ii)).")
        else:
            off = next((g for g in got if g[2]), None)
            maybe = bool(dyn and not config)   # app.config.js/ts may add it; only a resolved config can tell
            add("FAIL" if hard and not maybe else "WARN", "permissions", f"Code uses {what}{where(h[:2])} but no {keys[0]} will be in the "
                "built app" + (f" (the {off[2]} plugin's `{off[3]}: false` removes it)" if off else "")
                + (f", unless {dyn[0]} adds it" if maybe else "") + " (5.1.1(ii)).")
    all_keys = set(PLUGIN_PROPS) | set(k for k in plist if k.endswith("UsageDescription"))
    for key in (sorted(all_keys) if resolved else []):
        val, plug, prop = shipped(key)
        if val is None:
            continue
        known = any(key in keys for keys, *_ in SIGNALS)
        if val is DEFAULT:
            if key not in used_keys:
                add("WARN", "permissions", f"The {plug} plugin adds a default {key} and no code that needs it was found. "
                    f"Set `{prop}: false` on the plugin.")
            continue
        if plug and isinstance(plist.get(key), str) and plist[key].strip() != val.strip():
            add("WARN", "permissions", f"{key}: the {plug} plugin's `{prop}` differs from ios.infoPlist. The plugin text "
                f"wins in the built app, so the infoPlist wording never ships. Ships: \"{val}\"")
        if len(val) < 30 or "$(PRODUCT_NAME)" in val or re.match(r"^Allow .{1,40} to (access|use) (your |the )?[\w ]+\.?$", val):
            add("WARN", "permissions", f"{key} is generic (\"{val}\"). Say what the feature does with it (5.1.1(ii)).")
        if known and key not in used_keys:
            add("WARN", "permissions", f"{key} is declared but no code that needs it was found. Unused permission "
                "strings draw questions; remove it or confirm the use.")
    if plugins.get("expo-location", {}).get("isIosBackgroundLocationEnabled") is True and "NSLocationAlwaysUsageDescription" not in used_keys:
        add("WARN", "permissions", "expo-location has background location switched on and no background location code was found.")
    modes = plist.get("UIBackgroundModes") or []
    if modes:
        add("MANUAL", "permissions", f"Background modes declared: {', '.join(modes)}. Each must match something the app really does (2.5.4).")
    ents = [k for k in (ios.get("entitlements") or {})]
    if any("family-controls" in e for e in ents):
        add("MANUAL", "permissions", "Family Controls: confirm the Distribution entitlement is approved for the app and "
            "every extension bundle ID, the copy says it is a tool people set for themselves (not parental control), "
            "and an emergency unlock is always reachable.")
    if ents:
        add("MANUAL", "permissions", f"Entitlements declared: {', '.join(ents)}. Each must be used by the app.")

    # --- build config
    if not resolved:
        pass
    elif "ITSAppUsesNonExemptEncryption" in plist or "usesNonExemptEncryption" in (ios.get("config") or {}):
        add("PASS", "build", "Export-compliance (encryption) answer is set in the config.")
    else:
        add("WARN", "build", "ITSAppUsesNonExemptEncryption is not set in ios.infoPlist; every build will wait on the export-compliance question.")
    if resolved and (ios.get("privacyManifests") or {}).get("NSPrivacyAccessedAPITypes"):
        add("PASS", "build", "App privacy manifest declared (ios.privacyManifests).")
    elif resolved:
        add("WARN", "build", "No ios.privacyManifests in the config. Declare the required-reason APIs the app and its "
            "packages use (UserDefaults CA92.1, FileTimestamp C617.1, SystemBootTime 35F9.1, DiskSpace E174.1 are the usual four).")
    tdir = os.path.join(root, "targets")
    if os.path.isdir(tdir):
        for t in sorted(os.listdir(tdir)):
            tp = os.path.join(tdir, t)
            if os.path.isdir(tp) and not os.path.exists(os.path.join(tp, "PrivacyInfo.xcprivacy")):
                swift = [(f, open(os.path.join(tp, f), errors="replace").read()) for f in os.listdir(tp) if f.endswith(".swift")]
                if hits(r"UserDefaults", swift):
                    add("WARN", "build", f"Extension targets/{t} uses UserDefaults and has no PrivacyInfo.xcprivacy.")
    if ios.get("supportsTablet") is True:
        add("MANUAL", "build", "supportsTablet is true: 13-inch iPad screenshots are required and review will run the app on an iPad. Open every screen at iPad size.")
    if (expo.get("updates") or {}).get("url"):
        add("MANUAL", "build", "Over-the-air updates are on: after approval they may fix bugs but must not change what the app does (2.5.2).")

    # --- environment and secrets
    eas, ep = None, os.path.join(root, "eas.json")
    if os.path.exists(ep):
        try:
            eas = json.load(open(ep))
        except ValueError:
            add("MANUAL", "build", "eas.json could not be read as plain JSON (comments?), so the production environment variables were not checked.")
    if isinstance(eas, dict):
        profiles = eas.get("build") or {}
        chain, cur = [], profiles.get("production") or {}
        while cur and len(chain) < 8:
            chain.append(cur)
            cur = profiles.get(cur.get("extends") or "") or {}
        env = {}
        for prof in reversed(chain):
            env.update(prof.get("env") or {})
        dotenv = set()
        for f in (".env", ".env.production"):
            fp = os.path.join(root, f)
            if os.path.exists(fp):   # names only; values are never read into the report
                dotenv.update(re.findall(r"^\s*(?:export\s+)?([A-Z0-9_]+)\s*=", open(fp, errors="replace").read(), re.M))
        ign = next((g for g in (".easignore", ".gitignore") if os.path.exists(os.path.join(root, g))), None)
        env_uploaded = not (ign and re.search(r"^\s*/?\.env", open(os.path.join(root, ign), errors="replace").read(), re.M))
        names = set()
        for _, text in client:
            names.update(re.findall(r"process\.env\.(EXPO_PUBLIC_[A-Z0-9_]+)", text))
        debugish = re.compile(r"(^|_)(BYPASS|DEBUG|SKIP|MOCK|FAKE|DEV|TEST)(_|$)")
        for n in sorted(names):
            if debugish.search(n):
                if str(env.get(n, "")).lower() not in ("", "0", "false"):
                    add("FAIL", "build", f"{n} looks like a debug switch and is set in the eas.json production profile.")
                continue
            if n in env or (n in dotenv and env_uploaded):
                continue
            only_local = " It is only in a local .env file that is not uploaded with the build." if n in dotenv else ""
            add("WARN", "build", f"{n} is read by the app but is not in the eas.json production profile.{only_local} Unless it "
                "is set as an EAS environment variable for production (expo.dev, Environment variables), the store build ships without it.")
    for pat in SECRETS:
        h = hits(pat, client + cfg_files)
        if h:
            add("FAIL", "build", f"A secret-looking value is in files that ship in the app{where(h)}. Move it to the server and rotate it.")
    h = hits(r"https?://(localhost|127\.0\.0\.1|10\.\d+\.|192\.168\.)|https?://[^\s'\"`]*\.invalid\b|https?://[^\s'\"`]*example\.com|ngrok|trycloudflare\.com|//staging\.|lorem ipsum",
             client + cfg_files, re.I, limit=8)
    if h:
        add("WARN", "build", f"Placeholder, local or staging addresses in shipped code{where(h)}. Fine only if a production build can never reach them (2.1).")
    for path, text in client:
        b = os.path.basename(path).lower()
        if re.search(r"(^|[\\/])(src[\\/])?app[\\/]", path) and re.match(r"(debug|dev|devtools|playground|storybook|sandbox|kitchen-?sink)\b", b) and "__DEV__" not in text:
            add("WARN", "build", f"{path} looks like a development screen and has no __DEV__ guard; it may be reachable by deep link in the store build (2.1).")

    # --- purchases
    if hits(r"react-native-purchases|react-native-adapty|expo-iap|react-native-iap|superwall|StoreKit", client):
        if hits(r"restore", client, re.I):
            add("PASS", "purchases", "A restore-purchases path exists in code. Confirm the button is on the paywall.")
        else:
            add("FAIL", "purchases", "Purchases are sold but nothing in the code restores them (3.1.1).")
        if not hits(r"stdeula|terms", client, re.I):
            add("WARN", "purchases", "No Terms of Use (EULA) link found in the app. Subscriptions need Terms and Privacy links on the paywall (3.1.2).")
        if not hits(r"privacy", client, re.I):
            add("WARN", "purchases", "No privacy policy link found in the app (5.1.1(i)).")
        if hits(r"trial", client, re.I) and not hits(r"checkTrialOrIntroductoryPriceEligibility|[Ii]ntroEligib|isEligibleForIntro|eligib", client):
            add("WARN", "purchases", "The paywall mentions a trial but no intro-offer eligibility check was found. A returning subscriber would be promised a free trial and charged.")
        add("MANUAL", "purchases", "On the paywall, confirm by eye: the full billed price and period are the most prominent price; trial wording says what is charged and when; auto-renew and how to cancel are stated; lifetime is described as one-time (3.1.2).")
    # --- accounts
    auth = hits(r"firebase/auth|react-native-firebase/auth|supabase\.auth|@clerk/|expo-auth-session|react-native-auth0|"
                r"expo-apple-authentication|createUserWithEmail|\b(sign|log)_?[Ii]n\w*\(|\bpassword\b", client)
    social = hits(r"google-signin|GoogleSignin|fbsdk|provider:\s*['\"](google|facebook)", client)
    if social and not hits(r"expo-apple-authentication|AppleAuthentication|signInWithApple|provider:\s*['\"]apple", client):
        add("FAIL", "accounts", "Third-party social login without Sign in with Apple or an equivalent privacy-focused option (4.8).")
    if auth or social:
        if not hits(r"delete.{0,24}account|account.{0,24}delet|deleteUser", client, re.I):
            add("FAIL", "accounts", f"The app has sign-in code{where((auth or social)[:2])} but no in-app account deletion was found (5.1.1(v)).")
        add("MANUAL", "accounts", "Login exists: the review notes need a working demo account (no two-factor, not expiring, with data in it).")
    else:
        add("PASS", "accounts", "No login code found (looked for common auth libraries, sign-in calls and password fields). If that is right, the review notes should say no login is needed.")
    # --- data leaving the device
    ai = hits(r"api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis|@anthropic-ai/sdk|from ['\"]openai['\"]|@google/generative-ai|api\.groq\.com|api\.mistral\.ai|openrouter\.ai|api\.replicate\.com|\bclaude-(haiku|sonnet|opus|fable)|\bgpt-[45]|\bgemini-\d", client + server)
    if ai:
        if not hits(r"\b(Anthropic|OpenAI|Google Gemini|Gemini|Mistral|Groq)\b", client):
            add("WARN", "privacy", f"User data goes to a third-party AI service{where(ai[:2])} and the app never names the provider. Apple expects the user to be told who gets the data and to agree before the first send (5.1.2(i)).")
        add("MANUAL", "privacy", "Third-party AI in use: confirm an agree step runs before the first send, that no code path sends without it, and that the privacy policy and App Privacy label say the same thing.")
    if hits(r"react-native-google-mobile-ads|fbsdk|appsflyer|react-native-adjust|react-native-branch", client) and not hits(r"requestTrackingPermissionsAsync|ATTrackingManager", client):
        add("WARN", "privacy", "An advertising or attribution SDK is present with no App Tracking Transparency prompt (5.1.2).")
    sdks = sorted(set(m for _, t in client for m in re.findall(r"from ['\"](react-native-purchases|@sentry/react-native|posthog-react-native|@amplitude/[\w-]+|mixpanel-react-native|@react-native-firebase/[\w-]+|react-native-adapty|expo-notifications|react-native-google-mobile-ads|appsflyer[\w-]*)", t)))
    add("MANUAL", "privacy", "App Privacy label must cover every SDK that sends data" + (f" (found: {', '.join(sdks)})" if sdks else "") + " and match the privacy policy.")
    # --- copy
    h = hits(r"['\"`>][^'\"`\n]*\bApple ID\b", client)
    if h:
        add("WARN", "copy", f"\"Apple ID\" in user-facing text{where(h)}; Apple now calls it \"Apple Account\".")
    h = hits(r"['\"`][^'\"`\n]*\b(cures?|diagnos(e|es|is|ed|ing)|clinically proven|medical[- ]grade|treats? (anxiety|depression|insomnia|adhd))\b", client, re.I)
    if h:
        add("WARN", "copy", f"Health or medical claims in app text{where(h)} (1.4.1). Remove them or be ready to prove them.")


# ------------------------------------------------------------------ listing scan

TRADEMARKS = r"\b(iphone|ipad|ipod|apple|ios|icloud|siri|airpods|macbook|imessage|facetime|app store|apple watch|testflight|carplay|airplay|homekit)\b"
OTHER_PLATFORMS = r"\b(android|google play|play store)\b"
# age-rating fields Apple leaves empty on an approved app (regional overrides and follow-up fields)
AGE_OPTIONAL = {"developerAgeRatingInfoUrl", "gracRatingClassificationNumber", "kidsAgeBand", "koreaAgeRatingOverride",
                "ageRatingOverride", "ageRatingOverrideV2", "socialMediaAgeRestricted"}


def load_asc():
    """The read-only App Store Connect helper that ships next to this script."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import asc_read
    except ImportError as e:   # pyjwt or requests missing
        add("MANUAL", "listing", f"App Store Connect was not checked: {e}. Run: pip install pyjwt cryptography requests")
        return None
    return asc_read


def try_get(asc, path, **params):
    try:
        return asc.get(path, **params)
    except RuntimeError:
        return {}


def attrs(resp):
    return ((resp or {}).get("data") or {}).get("attributes")


def scan_listing(app_q, version=None):
    asc = load_asc()
    if not asc:
        return
    import requests
    app = asc.find_app(app_q)
    aid = app["id"]
    vs = asc.versions(aid)
    if version:
        v = asc.find_version(aid, version)
    else:
        v = next((x for x in vs if x["attributes"]["appStoreState"] in asc.EDITABLE), vs[0] if vs else None)
    if not v:
        add("FAIL", "listing", "The app has no iOS version in App Store Connect.")
        return
    va = v["attributes"]
    first = len(vs) <= 1
    add("PASS", "listing", f"{app['attributes']['name']} {va['versionString']} is {va['appStoreState']}; release type {va.get('releaseType')}.")

    info = asc.app_info(aid)
    name_words, has_subs = set(), False
    groups = asc.get_all(f"/v1/apps/{aid}/subscriptionGroups")
    iaps = asc.get_all(f"/v1/apps/{aid}/inAppPurchasesV2")
    has_subs = bool(groups)

    # --- name, subtitle, privacy URL per locale
    urls = {}
    for loc in asc.get_all(f"/v1/appInfos/{info['id']}/appInfoLocalizations"):
        at, lc = loc["attributes"], loc["attributes"]["locale"]
        name, sub = at.get("name") or "", at.get("subtitle") or ""
        for label, text in (("name", name), ("subtitle", sub)):
            if len(text) > 30:
                add("FAIL", "listing", f"{lc} {label} is {len(text)} characters (max 30).")
            m = re.search(TRADEMARKS, text, re.I)
            if m:
                add("FAIL", "listing", f"{lc} {label} contains the Apple trademark \"{m.group(0)}\" (2.3.7; Apple has cited 5.2.5).")
            if re.search(OTHER_PLATFORMS, text, re.I):
                add("FAIL", "listing", f"{lc} {label} mentions another platform (2.3.10).")
            if re.search(r"(?<!\w)(free|gratis|#1|best)(?!\w)", text, re.I):
                add("WARN", "listing", f"{lc} {label} makes a price or ranking claim (\"{text}\") (2.3.7).")
        if lc == "en-US":
            name_words = set(w for w in re.findall(r"[a-z0-9]+", (name + " " + sub).lower()) if len(w) > 2)
        if not sub:
            add("WARN", "listing", f"{lc}: no subtitle.")
        if at.get("privacyPolicyUrl"):
            urls[at["privacyPolicyUrl"]] = f"{lc} privacy policy"
        else:
            add("FAIL", "listing", f"{lc}: no privacy policy URL (5.1.1(i)).")

    # --- version text, screenshots, URLs per locale
    eula = bool(try_get(asc, f"/v1/apps/{aid}/endUserLicenseAgreement").get("data"))
    need = ("description", "keywords") if first else ("description", "keywords", "whatsNew")
    for loc in asc.get_all(f"/v1/appStoreVersions/{v['id']}/appStoreVersionLocalizations"):
        at, lc = loc["attributes"], loc["attributes"]["locale"]
        miss = [k for k in need if not at.get(k)]
        if miss:
            add("FAIL", "listing", f"{lc}: missing {', '.join(miss)}.")
        kw = at.get("keywords") or ""
        if len(kw.encode("utf-8")) > 100:   # Apple counts bytes, so accented and non-Latin letters count double or more
            add("FAIL", "listing", f"{lc} keywords are {len(kw.encode('utf-8'))} bytes (max 100).")
        m = re.search(TRADEMARKS, kw.replace(",", " , "), re.I)
        if m:
            add("FAIL", "listing", f"{lc} keywords contain the Apple trademark \"{m.group(0)}\" (2.3.7; Apple has cited 5.2.5).")
        if ", " in kw:
            add("WARN", "listing", f"{lc} keywords have spaces after commas; they waste characters.")
        if lc == "en-US":
            dup = sorted(w for w in set(re.findall(r"[a-z0-9]+", kw.lower())) if w in name_words)
            if dup:
                add("WARN", "listing", f"{lc} keywords repeat words already in the name or subtitle: {', '.join(dup)}.")
        body = " ".join(at.get(k) or "" for k in ("description", "promotionalText", "whatsNew"))
        if re.search(OTHER_PLATFORMS, body + " " + kw, re.I):
            add("FAIL", "listing", f"{lc} text mentions another platform (2.3.10).")
        if re.search(r"[$€£]\s?\d", body):
            add("WARN", "listing", f"{lc} description states a price. Prices differ by country and go stale; drop the figure or keep it in sync.")
        if re.search(r"\b(beta|coming soon|test version)\b", body, re.I):
            add("WARN", "listing", f"{lc} text suggests unfinished or future features (2.2, 2.3.1).")
        if has_subs and not eula and not re.search(r"terms|eula", body, re.I):
            add("WARN", "listing", f"{lc}: subscriptions are sold but the description has no Terms of Use (EULA) link and no custom EULA is set (3.1.2).")
        if has_subs and not re.search(r"privacy", body, re.I):
            add("WARN", "listing", f"{lc}: subscriptions are sold but the description has no privacy policy link (3.1.2).")
        for k, label in (("supportUrl", "support URL"), ("marketingUrl", "marketing URL")):
            if at.get(k):
                urls[at[k]] = f"{lc} {label}"
            elif k == "supportUrl":
                add("FAIL", "listing", f"{lc}: no support URL.")
        sets = asc.get_all(f"/v1/appStoreVersionLocalizations/{loc['id']}/appScreenshotSets")
        if not sets:
            add("FAIL" if lc == "en-US" else "WARN", "listing", f"{lc}: no screenshots.")
        for s in sets:
            n = len(asc.get_all(f"/v1/appScreenshotSets/{s['id']}/appScreenshots"))
            level = "PASS" if n >= 3 else "WARN"
            add(level, "listing", f"{lc} {s['attributes']['screenshotDisplayType']}: {n} screenshots.")
    add("MANUAL", "listing", "Screenshots: confirm by eye that they show the app in use from this build, any price shown is right, and nothing private or trademarked is visible (2.3.3).")
    add("MANUAL", "listing", "Read the description against the code: every claim must be something this build does (2.3.1).")
    for url, label in urls.items():
        try:
            r = requests.get(url, timeout=25, allow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (preflight link check)"})
            level = "PASS" if r.status_code == 200 else "WARN" if r.status_code in (401, 403, 429) else "FAIL"
            add(level, "listing", f"{label} {url} -> HTTP {r.status_code}." + (" The site may be blocking automated checks; open it in a browser." if level == "WARN" else ""))
        except requests.RequestException as e:
            add("FAIL", "listing", f"{label} {url} did not load ({type(e).__name__}).")

    # --- app-level answers
    a = attrs(try_get(asc, f"/v1/apps/{aid}")) or {}
    add("PASS" if a.get("contentRightsDeclaration") else "FAIL", "answers", f"Content rights declaration: {a.get('contentRightsDeclaration')}.")
    cat = try_get(asc, f"/v1/appInfos/{info['id']}/primaryCategory").get("data")
    add("PASS" if cat else "FAIL", "answers", f"Primary category: {cat['id'] if cat else None}.")
    age = attrs(try_get(asc, f"/v1/appInfos/{info['id']}/ageRatingDeclaration"))
    if age is None:
        add("MANUAL", "answers", "Could not read the age rating answers.")
    else:
        unset = sorted(k for k, val in age.items() if val is None and k not in AGE_OPTIONAL)
        add("FAIL" if unset else "PASS", "answers", "Age rating: " + (f"unanswered questions: {', '.join(unset)}." if unset else "every question answered."))
    if not va.get("copyright"):
        add("WARN", "answers", "No copyright line on the version.")
    add("PASS" if try_get(asc, f"/v1/apps/{aid}/appPriceSchedule").get("data") else "FAIL", "answers", "App price schedule set." )
    add("PASS" if try_get(asc, f"/v2/appAvailabilities/{aid}").get("data") else "FAIL", "answers", "Country availability set.")
    add("MANUAL", "answers", "Not readable by the API, check in App Store Connect: App Privacy is published and current; the regulated-medical-device question is answered; EU trader status is set. These are declarations the account holder approves.")

    # --- build and review notes
    b = try_get(asc, f"/v1/appStoreVersions/{v['id']}/build").get("data")
    if b:
        ba = b["attributes"]
        add("PASS" if ba.get("processingState") == "VALID" and not ba.get("expired") else "FAIL", "review",
            f"Build {ba.get('version')} attached ({ba.get('processingState')}{', expired' if ba.get('expired') else ''}).")
    else:
        add("FAIL", "review", "No build attached to the version.")
    rd = attrs(try_get(asc, f"/v1/appStoreVersions/{v['id']}/appStoreReviewDetail"))
    if not rd:
        add("FAIL", "review", "No App Review information (contact and notes) on the version.")
    else:
        miss = [k for k in ("contactFirstName", "contactLastName", "contactPhone", "contactEmail") if not rd.get(k)]
        if miss:
            add("FAIL", "review", f"Review contact is missing: {', '.join(miss)}.")
        elif not str(rd["contactPhone"]).strip().startswith("+"):
            add("WARN", "review", "Review contact phone should be in international format (+1...).")
        notes = rd.get("notes") or ""
        if len(notes) < 200:
            add("WARN", "review", f"Review notes are {len(notes)} characters. Write what the app does, how to test it fast, why each permission is asked, and how to get past the paywall (see references/review-notes-template.md).")
        else:
            add("PASS", "review", f"Review notes present ({len(notes)} of 4000 characters).")
        if rd.get("demoAccountRequired") and not (rd.get("demoAccountName") and rd.get("demoAccountPassword")):
            add("FAIL", "review", "A demo account is marked required but its name or password is empty (2.1).")
        if not rd.get("demoAccountRequired"):
            add("MANUAL", "review", "No demo account is set. Right only if the app has no login.")

    # --- products
    for g in groups:
        if not asc.get_all(f"/v1/subscriptionGroups/{g['id']}/subscriptionGroupLocalizations"):
            add("FAIL", "products", f"Subscription group {g['attributes'].get('referenceName')} has no localization.")
        for s in asc.get_all(f"/v1/subscriptionGroups/{g['id']}/subscriptions"):
            check_product(asc, s, f"/v1/subscriptions/{s['id']}/subscriptionLocalizations", f"/v1/subscriptions/{s['id']}/appStoreReviewScreenshot", first)
    for p in iaps:
        check_product(asc, p, f"/v2/inAppPurchases/{p['id']}/inAppPurchaseLocalizations", f"/v2/inAppPurchases/{p['id']}/appStoreReviewScreenshot", first)
    if groups or iaps:
        add("MANUAL", "products", "Buy each product once in the sandbox from the build being submitted. A paywall that cannot load its products is the most common first-submission rejection (2.1).")


def check_product(asc, p, loc_path, shot_path, first):
    at = p["attributes"]
    pid, state = at.get("productId"), at.get("state")
    problems = []
    if state == "MISSING_METADATA":
        problems.append("state is Missing Metadata")
    try:
        if not asc.get_all(loc_path):
            problems.append("no display name or description")
    except RuntimeError:
        pass
    if not try_get(asc, shot_path).get("data") and state not in ("APPROVED",):
        problems.append("no review screenshot")
    if problems:
        add("FAIL", "products", f"{pid}: {'; '.join(problems)}.")
    elif state == "READY_TO_SUBMIT":
        add("PASS", "products", f"{pid} is ready and has never been reviewed. The first subscription and the first in-app purchase an app ever offers must be submitted together with a new app version (App Store Connect offers them on the version page); later ones can go alone.")
    else:
        add("PASS", "products", f"{pid}: {state}.")


# ------------------------------------------------------------------ main

def listing_text(app_q, version, out):
    """Every locale's name, subtitle, description, keywords, promo text and What's New, as JSON."""
    asc = load_asc()
    if not asc:
        sys.exit("App Store Connect helper unavailable (see the MANUAL line above).")
    app = asc.find_app(app_q)
    v = asc.find_version(app["id"], version)
    info = asc.app_info(app["id"])
    names = {l["attributes"]["locale"]: l["attributes"] for l in asc.get_all(f"/v1/appInfos/{info['id']}/appInfoLocalizations")}
    data = {"app": app["attributes"]["name"], "version": v["attributes"]["versionString"], "locales": {}}
    for l in asc.get_all(f"/v1/appStoreVersions/{v['id']}/appStoreVersionLocalizations"):
        at, loc = l["attributes"], l["attributes"]["locale"]
        n = names.get(loc, {})
        data["locales"][loc] = {"name": n.get("name"), "subtitle": n.get("subtitle"), **{k: at.get(k) for k in (
            "description", "keywords", "promotionalText", "whatsNew", "supportUrl", "marketingUrl")}}
    json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"wrote {len(data['locales'])} locales of {data['app']} {data['version']} to {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("project"); p.add_argument("dir"); p.add_argument("--config", help="resolved Expo config JSON (npx expo config --json)")
    p = sp.add_parser("listing"); p.add_argument("app"); p.add_argument("--version")
    p = sp.add_parser("all"); p.add_argument("dir"); p.add_argument("app"); p.add_argument("--version")
    p.add_argument("--config", help="resolved Expo config JSON (npx expo config --json)")
    for x in sp.choices.values():
        x.add_argument("--json", help="also write the findings to this file")
        x.add_argument("--quiet-pass", action="store_true", help="do not print PASS lines")
    p = sp.add_parser("listing-text"); p.add_argument("app"); p.add_argument("--version"); p.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "listing-text":
        listing_text(a.app, a.version, a.out)
        return
    if a.cmd in ("project", "all"):
        scan_project(a.dir, a.config)
    if a.cmd in ("listing", "all"):
        try:
            scan_listing(a.app, a.version)
        except (SystemExit, Exception) as e:   # a wrong app name or an API error must not hide the other findings
            add("FAIL", "listing", f"App Store Connect check stopped early: {e}")
    RES.sort(key=lambda r: ORDER[r[0]])
    for level, area, msg in RES:
        if level == "PASS" and a.quiet_pass:
            continue
        print(f"{level:<7}[{area}] {msg}")
    n = {k: sum(1 for r in RES if r[0] == k) for k in ORDER}
    print(f"\n{n['FAIL']} fail, {n['WARN']} warn, {n['MANUAL']} to confirm by hand, {n['PASS']} pass.")
    if a.json:
        json.dump([{"level": l, "area": ar, "message": m} for l, ar, m in RES], open(a.json, "w"), indent=1)
    sys.exit(1 if n["FAIL"] else 0)


if __name__ == "__main__":
    main()
