# kordon

A monitoring panel for small teams where everyone does a bit of everything. Servers, scheduled jobs, backups, data checks, websites and repositories on one screen, with alerts sent to Telegram.

![Overview](docs/genel.png)

Each server pushes a short report every five minutes. One Python process keeps the state, evaluates the rules and serves the panel. There is no database, no build step and no third-party package: Python's standard library on the server, plain HTML, CSS and JavaScript in the browser.

The interface is in Turkish.

## What it watches

- **Servers**: disk, load, memory, failed systemd units, Docker containers that stopped, restarted or went unhealthy.
- **Scheduled jobs**: every systemd timer with its last success, next run and exit code. A job can be marked as important, as a backup, as a known failure, or as "exit code 3 means not ready yet, try later".
- **Disks**: hourly free space for the last week and a fill-up forecast. The slope compares each hour with the same hour a day earlier, so a nightly backup that fills and frees 20 GB doesn't look like a trend.
- **Data quality**: results of checks that run next to the data. The panel shows them as a 41-day source/target calendar plus a list of checks, each linked to the job that produces it.
- **Websites**: read from Uptime Kuma. A site is reported down after two failed checks; certificates are flagged two weeks before expiry.
- **Repositories**: last push, open pull requests and CI status.

## Alerts

There are three levels. *Critical* is sent at once and repeated every six hours until it clears. *Important* is held until morning if it fires during quiet hours. *Info* never sends a message; it stays on the panel. A short summary goes out every morning at 09:00.

Most of the noise in a setup like this comes from things that fix themselves: a job that retries, a disk that dips while a backup runs, an upstream API that times out once. So a condition has to hold for a few minutes before it becomes an alert, and an open alert is not closed while its job is still running or its server has stopped reporting. Every opening and closing is kept, which gives the "what changed" view and a weekly report you can download.

## Layout

Five sections in the sidebar, tabs inside each one: overview, alerts, data, websites, technical. The numbers next to each section tell you where to look: red for a problem, yellow for something to check, grey for information only. On a phone the sidebar becomes a bottom tab bar.

The overview is a row of hanging cords, one per area, with a knot for every record. A knot's colour is its state, so a red knot halfway down the "quality" cord is visible from across the room.

![Data quality](docs/kalite.png)

![Phone](docs/mobil.png)

## Try it

```
python demo.py
```

Then open http://127.0.0.1:8080 (Python 3.11 or newer). The demo invents three servers, five websites, a week of alert history and a quality calendar. It runs the real rules and makes no network calls.

## Running it for real

| File | Role |
|---|---|
| `app.py` | collector, rules, Telegram sender, panel and API |
| `rapor.py` | agent; runs from cron on each server and pushes its report with a per-server token |
| `seyir.py` | alert history, 24-hour metrics and the disk forecast |
| `kalite.py` | validates and summarises data-quality results |
| `kurallar.ornek.json` | rules: important jobs, backups, thresholds, quiet hours. Re-read every round |
| `compose.ornek.yml` | read-only container, no capabilities, non-root user |
| `repo_sync.py` | optional: pulls repository summaries through the local GitHub CLI |

`/api/metin/<command>` returns ready-to-send text for a chat bot (status, alerts, quality, weekly summary); the bot itself is not part of this repository. Bind the port to a private network address such as a VPN or tailnet. The panel and API are read-only; the only write endpoint is the authenticated report endpoint. The agent sends numbers and unit names only, never file contents or logs. The page runs under a strict content security policy with no inline code and self-hosted fonts.

## Tests

```
python -m unittest
python demo.py & python ui_smoke.py
```

`ui_smoke.py` uses Playwright to open all 15 tabs at four screen widths, walk the guided tour, search, download the weekly report and simulate a dropped connection.

## License

The source is published for reading. No license is granted; all rights reserved.
