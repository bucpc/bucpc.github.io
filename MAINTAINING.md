# Maintaining the BUCPC website

Almost everything runs by itself. The leaderboard updates daily, photos get
resized automatically, and the site republishes on every change. This file
lists the few things a person has to do, and when.

> **Golden rule:** you only ever edit `site.yml`, files in `data/`, and folders
> in `photos/`. You never need to touch HTML, CSS or Python for routine updates.

---

## ✅ One-time setup (first owner)

- [ ] Create the GitHub **organization** `bucpc` (Free plan). Not a personal account.
- [ ] Create a **public** repo named exactly `bucpc.github.io` in it and upload these files.
- [ ] **Settings → Pages → Build and deployment → Source: GitHub Actions.**
- [ ] **Settings → Actions → General → Workflow permissions:** choose *Read and write permissions*.
- [ ] Open the **Actions** tab, select *Build and publish site*, and click **Run workflow**.
      The site appears at <https://bucpc.github.io> within a couple of minutes.
- [ ] Replace every `TODO` in `site.yml`, and delete the
      `SAMPLE DATA` entries in `data/*.yml` and the `photos/` sample folder.
- [ ] Discord: create an invite that **never expires** and put it in `site.yml`.
      *(Optional: enable the server widget and add the Server ID.)*
- [ ] Create the **alumni Google Form** (see below) and put its link in `site.yml`.
- [ ] Ask the CS department about the donation link. Until then, leave `donate_url` empty.
- [ ] Add **at least two other owners** to the organization (People → Invite → role *Owner*).

Do **not** turn on branch protection for `main`. The daily robot commits to `main`,
and protection would block it. Only org members can push. Everyone else has to send a
pull request, which is the review step you want anyway.

---

## 🏆 After each competition (about 10 minutes)

- [ ] Add an entry at the top of `data/competitions.yml`. Pick a new `id` like `2026-icpc-na-northeast`.
- [ ] Set `highlight: true` if it belongs in the Highlights section (e.g. ICPC regionals).
- [ ] Optionally add `teams` and `details`.
- [ ] Upload **up to 5 photos** to `photos/<id>/` (on GitHub: *Add file → Upload files*,
      then type `photos/<id>/` in the path). Any format works, including iPhone HEIC.
      They're resized and stripped of location data automatically.
- [ ] Only post photos where everyone shown agreed. Ask in the Discord post about the event.

## 📅 Start of each semester (2 minutes)

- [ ] Nothing to change. The leaderboard resets by itself
      (Spring: Jan 1 · Summer: Jun 1 · Fall: Sep 1).
- [ ] Post on Discord: *"Want to be on the leaderboard? Add your Codeforces handle to
      `data/members.yml` with a pull request."* Link: `https://github.com/bucpc/bucpc.github.io/edit/main/data/members.yml`

## 🎓 Every May, at graduation (about 20 minutes)

- [ ] Send the alumni Google Form to graduating members and post it on Discord.
- [ ] Copy new responses (only those who gave consent) into `data/alumni.yml`.
      For old entries whose job changed, update `now` and `as_of`.
- [ ] **Hand off ownership:** invite next year's officers as org owners. Remove graduating
      officers only once at least two new owners have accepted.
- [ ] Give this file to the new officers.

## 🔎 Once a year (5 minutes)

- [ ] Click every link in the footer, Discord button, course link and "More competitions at BU". Fix broken ones.
- [ ] Check the **Actions** tab for yellow warnings such as *"Codeforces handle not found"*.
      Remove or fix those handles in `data/members.yml`.

---

## Reviewing a pull request

1. Open the PR. The **Files changed** tab shows exactly which lines were added.
2. Wait for the green ✓ check. It builds the site and fails with a clear message
   (e.g. *"alumni.yml: 'Jane Doe' is missing: as_of"*) if something is wrong.
3. Looks fine and the check is green → **Merge pull request**. The site updates about a minute later.
4. Something's off → leave a comment and ask the author to fix it.

## Alumni Google Form

Create it from the club's shared Google account, not a personal one. Fields:

| Question | Type | Maps to |
|---|---|---|
| Full name | Short answer, required | `name` |
| Graduation year | Short answer, required | `class` |
| What are you doing now? (e.g. "Software Engineer @ Stripe") | Short answer, required | `now` |
| LinkedIn URL | Short answer, optional | `linkedin` |
| I agree to be listed on the public club website | Checkbox, required | consent |

Use the year you copy the entry as `as_of`.

## When something looks wrong

| Problem | Fix |
|---|---|
| My change isn't on the site | **Actions** tab → open the run with the red ✗ → read the error. It names the file and the entry. |
| Leaderboard looks stale | **Actions** → *Build and publish site* → **Run workflow**. |
| Actions says "scheduled workflow disabled" | Click **Enable workflow**. (A keepalive should prevent this, but just in case.) |
| Codeforces is down | Nothing to do. The previous leaderboard stays up until the next successful run. |
| A photo looks sideways | Delete it and re-upload. The resize step fixes the rotation tag. |
