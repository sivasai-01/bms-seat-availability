# BookMyShow availability checker

This repository contains a one-shot Python checker. Configure shows in `payload.py`; each GitHub Actions run checks every configured show and sends an ntfy alert when its current listing matches. There is no dashboard, web server, or saved state.

## Configure

1. In `payload.py`, set `NTFY_TOPIC` to your ntfy topic.
2. Add one dictionary per show to `WATCHES`. Copy the commented example and fill in the BookMyShow URL and labels. Use a direct seat-layout link to check actual seat availability.
3. Commit the repository. Keep it private because `payload.py` contains your ntfy topic.

`filters_enabled` controls row, seat range, and minimum consecutive seats together. When false, those three seat filters are ignored and any available seat matches. `date`, `screen`, and `showtime` are still applied when provided. Use `"date": "2026-12-31"` and a showtime such as `"7:30 PM"`.

## Trigger through GitHub API

The workflow is `.github/workflows/booking-watch.yml`. It can also be run manually from the repository's **Actions** tab. To trigger it from cron-job.org, create a `POST` request to:

`https://api.github.com/repos/OWNER/REPOSITORY/actions/workflows/booking-watch.yml/dispatches`

Set these headers:

```text
Accept: application/vnd.github+json
Authorization: Bearer YOUR_GITHUB_TOKEN
X-GitHub-Api-Version: 2022-11-28
Content-Type: application/json
```

Send this JSON body, changing `main` if your default branch has another name:

```json
{"ref":"main"}
```

The GitHub token needs permission to dispatch workflows (fine-grained token: **Actions: write** for this repository). GitHub normally responds `204 No Content` when dispatch succeeds. The cron service only starts the workflow; check the repository's **Actions** tab for its result.

The YAML also contains an optional commented GitHub schedule. Uncomment it if you want GitHub to run checks itself instead of calling the dispatch API.

## Alert behavior

Every time a run finds a match, it posts a priority 4 ntfy alert with movie, theatre, screen, date, showtime in IST, matching seats grouped like `B4-8`, and the configured BookMyShow link as the notification click target. With no state or deduplication, each run that still matches sends another alert. A failed check is printed in the workflow log; a failed ntfy request also makes that watch fail in the log.

Seat-layout checks call BookMyShow's read-only seat-layout service and decode the returned map. The notification reports seat numbers only when the seat map provides them. GitHub-hosted runners may be blocked or rate-limited by BookMyShow; such a check will show as failed in the Actions run log.
