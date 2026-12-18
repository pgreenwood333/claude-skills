# App Review checklist (iOS)

How to use it: keep the sections the app brief makes relevant, turn them into questions for the independent
audit, and add app-specific ones. "Script" marks what `preflight.py` already checks; everything else needs a
reader or a look at App Store Connect.

Guideline numbers are pointers, not quotes. Apple renumbers and adds rules; when a number decides something,
read the live text: https://developer.apple.com/app-store/review/guidelines/

Contents: 1 Completeness · 2 Listing · 3 Screenshots · 4 Privacy and data · 5 Permissions · 6 Purchases ·
7 Accounts · 8 Design and content · 9 Build · 10 App Store Connect answers · 11 Review notes · 12 Lessons

## 1. Completeness (2.1)

- The production server is live and stays live through review. No staging, local or placeholder addresses can be
  reached from a store build. (Script flags candidates; a reader confirms they are unreachable.)
- No development screens, skip buttons or test switches reachable in a store build, including by deep link.
  (Script flags unguarded dev routes and debug switches set in the production profile.)
- Every setting the app reads at build time exists in the production build environment, not only in a local file.
  (Script compares what the code reads with `eas.json`.)
- No placeholder text, empty screens without an explanation, or dead links.
- The app does not crash when a permission is denied, the network is off, or a purchase is cancelled.
- Nothing is hidden, switched on remotely after review, or different for reviewers (2.5.19; listing accuracy is 2.3.1).
- The exact build being submitted was run on a real device, start to finish, including a sandbox purchase.

## 2. Listing (2.3)

- Name and subtitle 30 characters each, keywords 100. (Script.)
- No Apple trademarks in name, subtitle or keywords in any language (2.3.7; Apple has also cited 5.2.5 for this), no
  competitor brands, no other platforms anywhere (2.3.10). (Script checks trademarks and platforms; competitor brands need a reader.)
- No price or ranking claims in the name or subtitle ("free", "#1", "best") (2.3.7). (Script.)
- Keywords: no spaces after commas, no words already in the name or subtitle, only terms the app really serves.
  Irrelevant keywords are both a rejection risk and bad for ranking. (Script checks the first two.)
- Every claim in the description, subtitle and promotional text is something this build does. Counts, limits and
  "every/always/never" wording are where this goes wrong.
- Prices in the description match the live prices, or are left out. (Script flags any figure.)
- Subscriptions: a Terms of Use (EULA) link and a privacy policy link in the description, or a custom EULA set in
  App Store Connect (3.1.2, which points to the Schedule 2 terms). Apple's standard EULA link counts. (Script looks
  for "terms" or "eula" and "privacy" in the description.)
- Support URL, marketing URL and privacy policy URL load, for every language. (Script.)
- No promises of future features, no "beta" (2.2). (Script flags the words.)
- No health or medical claims the app cannot back (1.4.1). (Script flags a few words in app text.)

## 3. Screenshots and previews (2.3.3, 2.3.4)

- They show the app in use, from this build's screens. Not just a logo, a login screen or pure marketing art.
- Any price visible in a screenshot is the real price.
- Nothing private in them: real names, addresses, map coordinates, other people's content.
- No images of Apple devices other than a plain frame, no Apple trademarks in captions used as branding.
- Every supported device family has a set. If the app supports iPad, 13-inch iPad screenshots are required and the
  iPad layout gets reviewed. (Script reports the sets and counts, and flags iPad support.)
- App previews are screen recordings of the app only.

## 4. Privacy and data (5.1)

- A privacy policy is published, linked in the listing, and reachable inside the app (5.1.1(i)).
- The policy, the App Privacy label and the code agree with each other. Read all three side by side.
- The App Privacy label covers the app's own data and every SDK: purchases, crash reports, analytics, ad
  attribution, anything sent to a server. It is published, not a draft.
- Data sent to a third party, and to a third-party AI service in particular: before the first send, the user is
  told who receives it and what is sent, and agrees (5.1.2(i)). Naming the provider only in the web policy is not
  enough. No code path may send without the agreement, including for people who installed before it was added.
  (Script detects AI providers and whether the app names one; a reader confirms the flow.)
- Only data the feature needs is required. Features that do not need an account or a permission work without it.
- Tracking across apps or sites requires the App Tracking Transparency prompt first (5.1.2). (Script flags ad SDKs
  with no prompt.)
- Health, fitness and medical data is not used for advertising and not stored in iCloud (5.1.3).
- Apps for children have their own, stricter rules (1.3, 5.1.4): no third-party analytics or ads.
- No secret keys inside the app. (Script.)

## 5. Permissions (5.1.1)

- Every permission the code can trigger has a usage string, and the string says what the feature does with the
  data in plain words (5.1.1(ii)). (Script.)
- Check what actually ships: in Expo, a plugin's own permission setting overrides `ios.infoPlist`, and some plugins
  add strings by default (microphone, "always" location) for things the app never does. (Script.)
- When the app shares an image, the share sheet's "Save Image" needs `NSPhotoLibraryAddUsageDescription` (reported
  in developer forums as a crash without it; not in Apple's docs). (Script flags image-sharing libraries; plain text
  sharing is not flagged.)
- No declared permission, entitlement or background mode goes unused. (Script flags unused strings and lists
  entitlements and background modes for a reader.)
- A screen shown before a system permission prompt has a neutral button ("Continue", "Next"), never one that
  imitates the system's Allow, and never blocks the prompt's own choice (5.1.1(iv)).
- Declining a permission leaves the user with a working app or a clear explanation and a way to Settings.
- Permissions are asked when the feature is first used, not all at launch.

## 6. Purchases and subscriptions (3.1)

- Digital features are sold through in-app purchase only (3.1.1).
- A Restore Purchases control is on the paywall. (Script checks that restore code exists.)
- For each plan, the full billed amount and period are at least as prominent as any per-week or per-month
  breakdown (3.1.2).
- Trial wording says what is charged and when ("3 days free, then $29.99 a year"), and is only shown to people
  eligible for the trial. (Script flags a trial with no eligibility check.)
- Auto-renewal and how to cancel are stated before purchase. Lifetime is described as a one-time purchase.
- Terms of Use and Privacy Policy links are on the paywall, including on its error state. (Script only checks that
  the words appear somewhere in the app; a reader confirms they are on the paywall.)
- The paywall loads its products in the review build. If a lookup fails or is slow, the paywall still shows
  something useful and a retry, never a dead end.
- A hard paywall is allowed. What trips review is a paywall that cannot be passed in the sandbox, or products not
  attached to the submission.
- A paying user can always finish or leave what they started; a failed subscription check never locks out someone
  who paid.
- No pressure tactics that misstate the offer (5.6, 3.1.2). Make cancelling no harder than subscribing; that is good
  practice and consumer law in many places, not a numbered guideline.

## 7. Accounts (4.8, 5.1.1(v))

- If the app creates accounts, it can delete them inside the app: a real deletion, not a deactivation or an email
  link (5.1.1(v)). (Script.)
- If it offers a third-party social login, it also offers Sign in with Apple or an equivalent option that limits
  data to name and email and lets the user hide their email (4.8). (Script.)
- Login is not required for features that do not need it.
- A working demo account is in the review fields: no two-factor, not expiring, with data in it.
- No accounts at all: say so in the first line of the review notes. (Script notes which case applies.)

## 8. Design and content

- More than a wrapped website (4.2), not a copy of another app (4.1), and not one more of a saturated kind with
  nothing distinct (4.3).
- User-generated content needs filtering, reporting, blocking and a published contact, with prompt action (1.2).
  AI-generated content shown to users counts.
- Screen Time / Family Controls apps: individual authorization for self-use, no claim of parental control unless it
  is one, Settings is never blocked, and an emergency way out is always reachable and cannot be locked by the app's
  own restrictions.
- System controls are not imitated or changed in surprising ways (alerts, the volume, the Stop button of an alarm).
  Where the app does something unusual, the review notes explain why.
- Apple's products are named correctly ("Apple Account", not "Apple ID"). (Script.)
- VoiceOver labels on controls, text that scales, readable contrast, Reduce Motion respected.
- The in-app rating prompt uses Apple's own sheet, is never shown during a task, and is not behind an incentive.

## 9. Build

- Public APIs only (2.5.1). Over-the-air updates fix bugs and do not change what the app does (2.5.2).
- Background modes match real behaviour (2.5.4).
- `ITSAppUsesNonExemptEncryption` is set. (Script.)
- A privacy manifest declares the required-reason APIs used by the app and its packages; app extensions that touch
  UserDefaults or files need their own. (Script.)
- Built with the Xcode and SDK version Apple currently requires for uploads.
- Version and build number are right, and the attached build is the one that was tested. (Script reports the build.)
- Works on IPv6-only networks; no hard-coded IPv4 addresses.

## 10. App Store Connect answers

- App Privacy: published. Age rating: every question answered, including newly added ones. (Script checks age rating.)
- Regulated medical device question answered. EU trader status set. Content rights answered. (Script checks
  content rights; the first two are not readable by the API.)
- Category, copyright, price and country availability set. (Script.)
- Agreements, tax and banking are active, or paid products will not load.
- Each product: display name, description, price, review screenshot, and for subscriptions a group name. An app's
  first subscription and first in-app purchase are submitted with a version; later ones can go alone. (Script checks
  state, localization and screenshot; not the price.)
- Entitlements that need Apple's approval (Family Controls distribution, CarPlay, critical alerts...) are granted
  for the app and for every extension bundle ID.
- These are declarations in the account holder's name. Recommend answers with reasons; enter them after a yes.

## 11. Review notes

- Contact name, phone in international format and email. (Script.)
- Notes written from `review-notes-template.md`: what it does, fastest test path, how to pass the paywall,
  permissions and why, where data goes, what is unusual and why. (Script checks they exist and are not a stub.)

## 12. Lessons learned

Add one line here after every rejection or near miss, with the date.

- An app update was rejected (Apple cited 5.2.5) for "iPhone" in a localized app name. Use the local word for
  phone in names, subtitles and keywords.
- Dec 2026: a permission sentence fixed in `ios.infoPlist` did not ship because the camera plugin's own
  setting overrode it. Check the plugin setting, or the built Info.plist.
- Dec 2026: a build setting the core feature needs (an `EXPO_PUBLIC_` variable) lived only in a local file. Check the production build
  environment for everything the code reads.
- Dec 2026: submission was blocked at the last step by declarations nobody had answered (medical device,
  two new age-rating questions). Look at these before build day.
