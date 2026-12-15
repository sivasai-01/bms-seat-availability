# BookMyShow availability checker

This repository contains a one-shot Python checker. Configure shows in `payload.py`; each GitHub Actions run checks every configured show, compares its seat map with `state.json`, and sends an ntfy alert for newly available matching seats. There is no dashboard or web server.

## Configure

1. In `payload.py`, set `NTFY_TOPIC` to your ntfy topic.
2. Add one dictionary per show to `WATCHES`. Copy the commented example and fill in the BookMyShow URL and labels. Use a direct seat-layout link to check actual seat availability.
3. Commit the repository. The workflow needs permission to write `state.json` back to the repository.

`filters_enabled` controls row, seat range, and minimum consecutive seats together. When false, those three seat filters are ignored and any available seat matches. When enabled, `row` accepts a single row such as `"B"`, a range such as `"A-J"`, or a comma-separated list such as `"A,C,E"`. `date`, `screen`, and `showtime` are still applied when provided. Use `"date": "2026-12-31"` and a showtime such as `"7:30 PM"`.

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

The cron-job.org GitHub token needs permission to dispatch workflows (fine-grained token: **Actions: write** for this repository). Separately, the workflow uses its built-in `GITHUB_TOKEN` with **Contents: write** to update `state.json`. GitHub normally responds `204 No Content` when dispatch succeeds. The cron service only starts the workflow; check the repository's **Actions** tab for its result.

The YAML also contains an optional commented GitHub schedule. Uncomment it if you want GitHub to run checks itself instead of calling the dispatch API.

## Alert behavior

The first successful check alerts for currently available seats that match your filters. It then saves the seat map; later checks alert only for newly available matching seats. Seats are grouped like `B4-8`, and the configured BookMyShow link is the notification click target. Each successful check updates `state.json`; the workflow commits and pushes it only when the seat map changes. If ntfy fails, that watch's old state is kept so the next run can retry. A failed check is shown in the workflow log.

`state.json` contains the latest available seat numbers keyed by seat-layout URL. Since it is committed to the repository, it is visible to anyone if your repository is public. Removing a watch from `payload.py` removes its saved state on the next run.

Seat-layout checks call BookMyShow's read-only seat-layout service and decode the returned map. The notification reports seat numbers only when the seat map provides them. GitHub-hosted runners may be blocked or rate-limited by BookMyShow; such a check will show as failed in the Actions run log.
