# Sample corpus

A small set of real documents for the demo and, from M2, the evaluations. A logistics firm's
staff could plausibly ask about all of it: safety on site, holiday and sick pay, drivers' hours,
and using a developer tool.

22 documents, 1.8 MB. **The documents are not in this repository** (decision D10): only their
addresses, licences, credit lines and hashes are. From `backend/`:

```sh
uv run cited fetch                     # download into evals/corpus/files/ and verify
uv run cited ingest ../evals/corpus    # index, with each document's address and credit line
```

PDFs are saved as published. Web pages are reduced to their main content: navigation, scripts,
images and styling are removed, and nothing is rewritten.

## The pinned snapshot

`sources.toml` is the machine-readable list. It records the sha256 of each saved file, taken
from the download of 14 December 2026, so that everyone evaluates against the same text.

- `fetch` skips a file that is already there with the right hash.
- A download that does not match is named and not saved, and the command exits with an error.
- `uv run cited fetch --accept-changes` saves the new versions and rewrites their hashes. Read
  what changed before committing them, and run the evaluations again.
- To check for changes when the files are already present, delete `files/` first.
- A web page's hash covers the reduced copy, so a change to how pages are reduced also shows
  as a mismatch.

## Licences

| Licence | Terms |
|---|---|
| OGL v3.0 | <https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/> |
| CC BY-SA 4.0 | <https://creativecommons.org/licenses/by-sa/4.0/> |

## Health and safety leaflets (PDF, with page numbers)

Licence: OGL v3.0. Each leaflet prints "© Crown copyright" and points to HSE for reuse; HSE's
[copyright page](https://www.hse.gov.uk/help/copyright.htm) places its content under the OGL,
except where stated, and excludes its logo.

Credit: "Contains public sector information published by the Health and Safety Executive and
licensed under the Open Government Licence v3.0."

| Title | Address |
|---|---|
| Manual handling at work: A brief guide (INDG143) | <https://www.hse.gov.uk/pubns/indg143.pdf> |
| Working with display screen equipment (INDG36) | <https://www.hse.gov.uk/pubns/indg36.pdf> |
| Workplace transport safety: A brief guide (INDG199) | <https://www.hse.gov.uk/pubns/indg199.pdf> |

## Staff handbook topics (HTML)

Licence: OGL v3.0, stated in the footer of every GOV.UK page.

Credit: "Contains public sector information from GOV.UK licensed under the Open Government
Licence v3.0."

| Topic | Addresses |
|---|---|
| Holiday entitlement | <https://www.gov.uk/holiday-entitlement-rights> and its parts `holiday-pay`, `booking-time-off`, `taking-holiday-before-leaving-a-job` |
| Statutory Sick Pay | <https://www.gov.uk/statutory-sick-pay> and its parts `what-youll-get`, `eligibility`, `how-to-claim` |
| Rest breaks at work | <https://www.gov.uk/rest-breaks-work> and its part `taking-breaks` |
| Drivers' hours | <https://www.gov.uk/drivers-hours/gb-domestic-rules> and <https://www.gov.uk/drivers-hours/eu-rules> |

## Help centre (HTML)

GitLab's product documentation. Licence: CC BY-SA 4.0, linked from the footer of each page. The
reduced copies that `fetch` writes to `files/gitlab/` are adaptations and carry the same
licence.

Credit: "GitLab Docs by GitLab, licensed under CC BY-SA 4.0."

| Page | Address |
|---|---|
| User passwords | <https://docs.gitlab.com/user/profile/user_passwords/> |
| Two-factor authentication | <https://docs.gitlab.com/user/profile/account/two_factor_authentication/> |
| SSH keys | <https://docs.gitlab.com/user/ssh/> |
| Personal access tokens | <https://docs.gitlab.com/user/profile/personal_access_tokens/> |
| Notification emails | <https://docs.gitlab.com/user/profile/notifications/> |
| Merge request approvals | <https://docs.gitlab.com/user/project/merge_requests/approvals/> |
| Protected branches | <https://docs.gitlab.com/user/project/repository/branches/protected/> |

The same pages can be read live through the site's sitemap, which the crawler does with its page
cap and rate limit:

```sh
uv run cited ingest https://docs.gitlab.com/sitemap.xml --prefix /user/profile/ --max-pages 20
```

## How the credit is shown

- Each document stores its public address and credit line.
- `cited search` prints the address under each passage and the credit lines under the results.
- Each reduced HTML file starts with a comment naming its source and licence.
- The web app should show the address and credit line in the source panel (M3).

## Considered and left out

| Source | Why |
|---|---|
| GitLab team handbook | The site's footer says "All Rights Reserved", and the repository's licence file covers "the GitLab Software", not the handbook text. |
| Basecamp handbook | No licence statement found in the repository. |
