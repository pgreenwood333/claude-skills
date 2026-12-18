# Worked example: a consumer app with an AI camera check

A consumer iOS app: the user photographs something, an AI service checks the photo through the app's own server, and
Screen Time keeps chosen apps locked until a task is done. Hard paywall, three products, no accounts. Approved on its
first submission in December 2026.

The day before, the independent audit said "not ready to submit" and listed these.

## Must fix (all three were small)

| Found | Why it mattered | Fix |
|---|---|---|
| The wake-up photo went to an AI provider with no screen naming the provider and no agree step. The provider was named only on the web privacy page. | Guideline 5.1.2(i): tell the user who gets their data and get agreement before the first send. | One-time "Agree and continue" step in onboarding naming the provider, enforced again before every send, with a link to the policy. |
| A results card could be shared as an image, and there was no `NSPhotoLibraryAddUsageDescription`. | "Save Image" in the share sheet crashes without it. A crash in review is a rejection. | Added the usage string. |
| A build setting the photo check needs (an `EXPO_PUBLIC_` variable) existed only in a local, untracked file. | The store build would have shipped with the core feature answering "not set up". | Confirmed it in the build service's production environment. |

## Should fix

- No privacy manifest for the app, and none for its three extensions (the app's was added; the extensions shipped
  without one and it was still approved).
- The paywall showed "Start free trial" to everyone, including people no longer eligible. Added an eligibility
  check, with a 3-second limit so a slow lookup cannot blank the paywall.
- The app picker in onboarding lacked the "don't pick this app itself" warning that the settings one had.
- The privacy policy said "no analytics software" while the purchases SDK recorded paywall views and ad
  attribution. Policy reworded, and the App Privacy label written to match.
- Listing claims the code did not fully deliver: one promised something repeats "until" a condition (it stops
  after a fixed number of tries), another said "every" option had a fallback (not all did). Reworded.
- Prices written into the description, which differ by country and go stale. They were kept, with a line added
  saying prices are in US dollars and may differ by country. Dropping the figures is the safer choice.

## What the second reviewer caught

After the fixes, a second fresh reviewer was asked only for defects. One: the new camera permission sentence was
set in `ios.infoPlist`, but the camera plugin's own `cameraPermission` setting still held the old sentence, and the
plugin setting wins. The fix would not have been in the build. `preflight.py` now checks for this.

## What only App Store Connect showed

- App Privacy had to be filled in on the website and published by the account holder: every data type the app and its SDKs
  collect (here: purchases, photos, product interaction, device ID, crash data), none linked to the user, none used
  for tracking.
- Submission was blocked by an unanswered regulated-medical-device declaration and two new age-rating questions.
- Each product needed a review screenshot of the paywall before it left "Missing Metadata".
- The three never-reviewed products, the app's first, had to be submitted together with the version.

## What was not verified at submission

Said plainly in the report: the final build had not been run on a phone, the rating prompt was untested on a
device, and no crash report had been received yet. It was approved anyway, but that is luck the next app should
not count on.
