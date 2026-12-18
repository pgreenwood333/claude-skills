---
name: app-review-preflight
description: Pre-submission App Store review check for an iOS app (built for Expo / React Native) - audits the code, the App Store listing, the in-app purchases and the App Review notes against Apple's App Review Guidelines so the app passes review the first time. Use it before ANY first submission or update goes to App Review, when someone asks "is this ready to submit", "will Apple approve this", "check my app against the guidelines", "preflight", "review check", "make sure we don't get rejected", after adding a paywall, a permission, an SDK, AI features or accounts, and when replying to or fixing an App Store rejection. Run it before submitting for review.
---

# App Review preflight

Most first-submission rejections are for things that were knowable the night before: a permission with no usage
string, a paywall missing a link, a listing that promises something the build does not do, a declaration nobody
answered. This skill is the routine that got a consumer iOS app with an AI camera check, Screen Time app locking and
a hard paywall approved on its first submission (December 2026). It found three must-fix problems and six should-fix ones the
day before submission; `references/example-case.md` has the list, and it is worth a minute to read because it shows
what "found" looks like.

The check has a mechanical half (a script) and a judgment half (an independent read of the code). Neither is enough
alone: the script cannot tell whether a consent screen is honest, and a reader will not notice a config value that
silently fails to ship.

Passing this check is not a promise of approval. Reviewers use discretion, and the guidelines change. When a
guideline number decides something, read the current text at https://developer.apple.com/app-store/review/guidelines/
instead of trusting a number in this skill.

The script, `scripts/preflight.py`, only reads: project files, App Store Connect (GET requests through
`scripts/asc_read.py`), and the listing's public URLs. The App Store Connect half needs an API key: put
`{"issuer_id": "...", "key_id": "..."}` in `~/.appstoreconnect/config.json` and the key file at
`~/.appstoreconnect/private_keys/AuthKey_<key_id>.p8` (create it in App Store Connect > Users and Access >
Integrations), and `pip install pyjwt cryptography requests`. Without a key, the project half still runs.

## 1. Write the app brief

Five lines, from the code and the user, before checking anything. Every later step is tailored from it.

- What the app does, in one sentence.
- What leaves the device, and where it goes (your server, an AI provider, analytics, crash reports, purchases).
- How it makes money (free, hard paywall, soft paywall, trial, which products).
- Accounts: none, optional, or required.
- Every permission and entitlement it asks for, and the feature each one serves.

## 2. Run the script

```bash
python3 ~/.claude/skills/app-review-preflight/scripts/preflight.py all "<expo project dir>" "<app>" --version <x.y.z>
```

`<app>` is the Apple ID, bundle ID or part of the name. Use `project <dir>` alone when the app is not in App Store
Connect yet, and `listing <app>` alone for a metadata-only update. `--quiet-pass` hides the PASS lines.

The script reads `app.json`. If the project uses `app.config.js` or `app.config.ts`, or settings come from code, give
it the resolved config, or the permission checks guess:

```bash
cd "<expo project dir>" && npx expo config --json > /tmp/resolved-expo-config.json
python3 ~/.claude/skills/app-review-preflight/scripts/preflight.py all "<expo project dir>" "<app>" --version <x.y.z> --config /tmp/resolved-expo-config.json
```

A bare React Native app (no Expo config) gets a MANUAL line instead of permission checks; read
`ios/<App>/Info.plist` against the code yourself.

Read every line. FAIL means fix it. WARN means a real risk or something that silently does not ship; decide each one
and write down why any is left. MANUAL lines are the script admitting what it cannot see; they are the to-do list
for steps 3 to 6, not noise.

## 3. Independent code audit

Give a fresh subagent (read-only, no edits) the app brief and a checklist built from `references/checklist.md`,
keeping only the sections the brief makes relevant and adding app-specific questions. Independence matters: whoever
wrote the code reads what they meant, not what is there. Ask for:

- PASS / FAIL / UNSURE for every item, with `file:line` evidence, and the exact user-facing text quoted where
  wording is the question (consent, paywall, permission primers).
- For each FAIL or UNSURE, the smallest concrete fix.
- A ranked close: must fix before submission, should fix, fine, and **what could not be verified**.
- Skepticism: verify by reading the actual screens, not comments or names.

Also have it read the listing text against the code and flag every claim the build does not deliver, and every
figure that can go stale. Pull the text to a file first and hand the reviewer the path:
`python3 ~/.claude/skills/app-review-preflight/scripts/preflight.py listing-text "<app>" --out /tmp/listing.json`
(it reads only).

## 4. Fix, then back-check the fixes

Fix the must-fix items and as many should-fix items as time allows. Then send a second fresh reviewer the list of
what changed and ask for defects only: would it break the build, crash, leave a user stuck, or fail to ship. On
the example app this second pass caught the one thing everything else missed: the new camera permission text was being
overridden by an older sentence in a plugin setting, so the fix would not have been in the build at all.

Re-run the script after the fixes. Then run the project's own type check and tests.

## 5. Listing and App Store Connect state

Work through the script's `listing`, `answers`, `review` and `products` lines, plus the ones it cannot read:

- **App Privacy label**: published, and it covers the app's own data and every SDK (purchases, crash reports,
  analytics, attribution). It must agree with the privacy policy and with what the code does.
- **Age rating**: Apple adds questions over time; an old answer set can have new blanks.
- **Regulated medical device** question and **EU trader status**.
- **Products**: each has a display name, description, price and a review screenshot of the paywall. An app's first
  subscription and first in-app purchase must be submitted together with an app version; later ones can be
  submitted alone; add them to the version on its App Store Connect page before submitting.
- **Name, subtitle, keywords**: no Apple trademarks (iPhone, iPad, iCloud...) and no competitor brands in any of
  the three, in any language. Descriptive use in the description is fine.

Declarations are the account holder's to make. App Privacy publishing, the medical-device answer, age-rating answers
and trader status are attestations in the user's name: prepare the recommended answer with a one-line reason for
each, show them, and enter them only after a clear yes. Age-rating answers can be sent through the App Store Connect
API (a PATCH to the app's `ageRatingDeclarations`); App Privacy, the medical-device question and trader status are
only on the App Store Connect website, so either the user enters them or, with their yes, they are entered in the
browser they are signed in to. Never sign in on their behalf.

## 6. Review notes

Write them from `references/review-notes-template.md`. The reviewer has a few minutes and no context; the notes are
where an unusual app gets understood instead of rejected. Say what the app does, the fastest way to see the core
feature, how to get past the paywall, why each permission is asked, and where any user data goes. If there is a
login, a working demo account goes in the demo-account fields.

## 7. Gate and report

Submit only when: the script has no FAIL, every WARN is fixed or explained, the audit's must-fix list is empty, the
back-check found nothing blocking, and a final `preflight.py listing "<app>" --version <x.y.z>` run is clean.
Submitting is the user's call; ask before it.

The exact build being submitted should have been run on a real iPhone, start to finish, with a sandbox purchase. If
it has not, that does not block "Ready to submit: yes", but it goes first under "Not verified" and the user decides.

Report in this shape, plainly, with nothing hidden:

```
Ready to submit: yes / no
Fixed: <what the check found and what was changed>
Left as is: <each remaining WARN or should-fix, with the reason>
Needs you: <declarations to approve, sandbox purchase to try, anything only the account holder can do>
Not verified: <what nobody tested: on-device behaviour, server settings, a live purchase>
```

"Not verified" is the most useful line in the report. A check that passed on paper while nobody ran the build on a
phone should say exactly that.

## After a rejection

Read the rejection message for the guideline number and the reviewer's own words, find that section in
`references/checklist.md`, and fix the cause in the build or the listing. Draft the reply for App Store Connect's
App Review messages (the version page, "App Review" section): what changed and where to see it. The user sends it,
or it is sent with their yes. Re-run steps 2 and 5 before resubmitting, because a metadata rejection often has a
second problem behind it. Add the lesson to `references/checklist.md` so the next app does not repeat it.

## Where the checklist comes from

Apple's App Review Guidelines, real rejections and approvals, and a read-through of the open-source
`mjmirza/app-store-compliance` checklist (read as a reference only; nothing from it is installed, run or copied here).
Keep that credit if you share or fork this skill.

## Files

- `scripts/preflight.py`: the mechanical checks. `--help` lists the commands.
- `references/checklist.md`: the full checklist by area, with what the script covers and what needs a reader.
- `references/review-notes-template.md`: the review-notes template and an approved example.
- `references/example-case.md`: what the check found on the example app, as a worked example.
