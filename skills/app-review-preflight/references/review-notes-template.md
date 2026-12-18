# Review notes

App Store Connect, version page, App Review Information, Notes. 4,000 characters at most. Plain text.

Write for someone who has never heard of the app and has a few minutes. Short labelled sections, numbered steps,
no marketing. Everything here must be true of the build being reviewed.

## Template

```
Thank you for reviewing <App Name>.

<No account or login is needed.>  OR  <Demo account: in the fields above. It has sample data and no two-factor.>

WHAT IT DOES
1. <Core feature in one or two sentences, naming any Apple framework that explains odd behaviour.>
2. <Where user data goes: "X is sent over HTTPS to our server, which asks <provider> to ... . It is not stored.
   This is disclosed in onboarding, on <screen> and in the privacy policy.">
3. <Any system-level power (Screen Time, background location, HealthKit): what it does, when, and how the user
   turns it off.>
4. <Anything a reviewer might read as a restriction or a dark pattern, explained: who sets it, how to get out.>

HOW TO TEST QUICKLY
- <Shortest path to the core feature, step by step, with times: "add an alarm two minutes ahead".>
- <How to get past the paywall: "please use a sandbox purchase (yearly with a 3-day free trial, weekly, or
  lifetime). Restore is on the paywall.">
- <A way to see the feature without waiting, if one exists.>
- <What happens when a server or permission is unavailable.>

PERMISSIONS
<Each permission, the feature it serves, when it is asked, and what stops working if it is declined.>

<Anything changed since the last review that the reviewer should look at.>
```

## What to cover, by app type

- **Hard paywall**: say that features need the subscription and ask the reviewer to use a sandbox purchase. Name
  every product.
- **Third-party AI**: name the provider, what is sent, that it is not stored (if true), and where the user agreed.
- **Screen Time / Family Controls**: say it uses individual authorization, that the user sets it for themselves,
  that it is not a parental control, and where the emergency way out is.
- **Location, camera, motion, health**: say whether data stays on the device.
- **Login required**: demo account in the dedicated fields, with data in it, valid for weeks.
- **Hardware or a real-world condition** (a gym, a car, a paired device): say how to see the feature without it,
  or attach a screen recording link.
- **Regional or remote-configured behaviour**: say what differs and why. Nothing may be hidden from review.

## Example: notes for a made-up app

The shape of a set of notes that was approved, rewritten for an invented plant-care app. Keep the headings, the
numbered "what it does", the exact taps to reach each feature and the paywall, and the line on where data goes.

```
Thank you for reviewing <App>.

No account or login is needed.

WHAT IT DOES
1. The user photographs a houseplant. The photo is sent over HTTPS to our server, which asks a third-party AI
   service (<provider name>) to identify the plant and spot common problems. The photo is not stored. The user is
   told this and taps "Agree and continue" before the first photo is sent; it is also in the privacy policy.
2. The app builds a watering schedule and sends local reminders. Reminders are scheduled on the device.
3. Plant care notes and photos the user saves stay on the device.

HOW TO TEST QUICKLY
- Complete onboarding. Identifying more than 3 plants needs <App> Plus, so the paywall appears on the 4th scan:
  please use a sandbox purchase (yearly with a 7-day free trial, or monthly). Restore Purchases, Terms and Privacy
  are on the paywall.
- Tap the camera button on the Plants tab and photograph any plant, or choose a plant photo from the library.
- If identification fails (no connection), the app lets the user pick the plant from a list, so nobody is stuck.
- Settings > Reminders shows the schedule; "Send test reminder" fires one in 5 seconds.

PERMISSIONS
Camera (to photograph a plant), Photos (to pick an existing plant photo), Notifications (watering reminders). Each
is asked for when the feature is first used, and the app works without the ones the user declines.

SUBSCRIPTIONS
<App> Plus Yearly and <App> Plus Monthly are submitted with this version. Purchases use StoreKit.
```
