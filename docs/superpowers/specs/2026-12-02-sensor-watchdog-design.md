# Sensor watchdog alert

Date: 2026-12-02. Status: agreed with the owner ("go do all the things").

## Why

On 2026-12-02 the 433 MHz gateway dropped off the network for about 90
minutes during an oil delivery. KeroTrack stopped receiving readings and
nothing said so: the only trace was `age_seconds` in `/api/health`. A dead
gateway or a flat sensor battery would go unnoticed for days.

## Goal

Send one notification when tank readings stop arriving, and one when they
come back, through the notifier channel that already exists (Apprise,
Gotify in the owner's install).

Non goals: diagnosing why readings stopped, alerting on sensor noise,
publishing the watchdog state to MQTT, UI changes beyond the new settings.

Anti goal: alert spam. One alert per outage, never one per check.

## Approaches considered

* **Uptime Kuma JSON query on `/api/health`.** No code, but it lives outside
  KeroTrack, so public users get nothing, and the owner would maintain the
  threshold in two places. Not chosen.
* **Alert from the ingest loop.** Ingest only runs when a reading arrives,
  so it cannot notice silence. Not chosen.
* **A scheduled watchdog job (chosen).** Same pattern as the buy planner:
  a cron job, a single row state table so a restart never resends, Apprise
  via `notifier.send`.

## Design

* New job `watchdog` in `scheduler/jobs.py`, cron from new setting
  `schedule.watchdog_cron` (default `*/10 * * * *`).
* New setting `alerts.sensor_silence_minutes` (int, default 90, three
  missed 30 minute broadcasts; 0 disables the watchdog).
* Last heard = the newest `readings.date` (any row, trusted or noise
  suppressed: a noisy reading still proves the chain is alive).
* New single row table `watchdog_state` (`id`, `alerted_at`,
  `last_heard_at`).
* Each run:
  * no readings at all, or no Apprise URLs: do nothing;
  * silent for longer than the threshold and not yet alerted: send
    "KeroTrack: no tank readings" with the last reading time and how long
    ago, then record `alerted_at` (only when the send succeeded, so a failed
    send retries next run);
  * alerted and a reading has arrived since: send "KeroTrack: tank readings
    back" with the length of the gap, then clear `alerted_at`.
* The job returns a small summary dict (state, minutes silent, sent) so
  `run-job` and the admin API show what happened.
* CLI `run-job watchdog` added for manual runs.

## Left to the builder

Message wording, logging, test layout.
