# Tank profile recalibration, confirmed refills and a history rebuild

Date: 2026-12-02. Status: agreed with the owner ("go do all the things",
including rewriting the stored history so it all lines up).

## Why

KeroTrack converts the sensor's air gap to litres with a straight line:
`litres = (height - air_gap) / height * capacity`, which is 8.9 L per cm on
the owner's tank at every depth. The tank is a Titan R1225 (label: 1,212 L
nominal = 97% of brimful, so about 1,250 L brimful; 2020 x 750 x 1400 mm
outside). It tapers at the top and the bottom, so litres per cm are not
constant.

Three metered deliveries give the evidence (sensor depth before and after):

| Delivery | Depth before and after | Litres | L per cm |
|---|---|---|---|
| 2024-10-10 | 27 to 76 cm | 500 | 10.2 |
| 2025-04-25 | 20 to 124 cm | 1,100 | 10.6 |
| 2026-12-02 | 35 cm to brim (137) | 996 | 9.8 |

A four point profile fits all three and the brim to within about 18 L
(under 2 cm of sensor quantisation):

| Depth (cm) | Litres |
|---|---|
| 0 | 0 |
| 20 | 95 |
| 124 | 1195 |
| 137 | 1250 |

Against it the straight line reads about 60 L high at 35 cm and about 85 L
high at 20 cm, which is exactly where the order by date is decided.

A second fault showed up in the same data: the live sanity bound suppressed
the real 2025-04-25 delivery as multipath noise (a 104 cm rise inside one 30
minute gap), and every reading after it stayed suppressed until a long gap
released the bound. The 2026-12-02 delivery was only detected because the
gateway happened to be offline for 90 minutes.

## Goals

1. Litres come from a configurable depth to litres profile.
2. A genuine delivery at the normal 30 minute cadence is detected, not
   suppressed.
3. The stored history is recomputed with the same code, so charts, usage,
   cost periods and the projection all agree.

Non goals: fitting the profile automatically from deliveries (the points
are entered by hand; a dry run report shows each delivery's residual),
changing thermal compensation, UI to edit the profile beyond the generic
settings form.

Anti goals: a different answer for live ingest and for the rebuilt
history; a public user without a profile seeing any change.

## Approaches considered

* **One correction offset.** Cheap, but the error changes sign and size
  with depth (fine mid tank, 85 L out near the bottom). Not chosen.
* **A geometric model of the R1225.** No published dimensions or dip chart
  could be found. Not chosen.
* **A piecewise linear profile in settings (chosen).** Exact at the
  calibration points, simple to extend with each new metered delivery, and
  an empty profile keeps today's straight line.

## Design

### Profile

* New setting `tank.profile` (json, default `[]`): a list of
  `[depth_cm, litres]` pairs, depth increasing, litres non decreasing,
  first point `[0, 0]`. Empty means the existing straight line.
* `ingest/recalc.py` gains `depth_to_litres(depth_cm, *, height_cm,
  capacity_l, profile)`: linear interpolation inside the profile, clamped to
  `[0, last litres]`. Both `calculate_compensated_volume` and
  `_raw_air_gap_litres` use it. `RecalcContext` carries the profile.
* When a profile is set, its last litres is the tank's capacity for every
  reading's percentage, litres to order and cost to fill. Other consumers
  (buy planner headroom, projection, digest) read `tank.capacity_l`, so the
  owner's install sets it to 1250 alongside the profile. Builder's call: no
  cross field validation between the two settings (saving them in either
  order must work); the setting's description says to keep them equal.
* Profile validation on save: at least two points, first `[0, 0]`, depth
  strictly increasing, litres never decreasing.
* The sanity bound's quantisation floor uses the steepest profile slope
  (litres per cm) instead of `capacity / height`, so 2 cm of jitter in the
  steep middle still passes. Builder's call: the bound gains a 0.01 L
  tolerance, because a jump of exactly 2 cm was being suppressed or not
  by floating point rounding (about 200 historical readings at real levels
  had been stamped as noise this way).
* The replay leaves the first ever reading's refill and leak flags as
  stored, since it has nothing to compare against.

### Confirmed refills

* `PreviousReading` gains the newest row's air gap and whether that row was
  noise suppressed.
* A rise that breaks the bound inside the cadence window is still
  suppressed on its first reading. If the next reading is within 2 cm of
  that suppressed reading and the rise over the trusted baseline is at least
  `detection.confirmed_refill_min_l` (new setting, default 300 L, well above
  the 2026 ghost echo plateaus of about 70 L and below the 500 L minimum
  order), the second reading is trusted and goes through normal refill
  detection.

### History rebuild

* New module `analysis/history_rebuild.py`, CLI `rebuild-history
  [--apply]`, dry run by default. It replays every `readings` row in date
  order through the same `process()` the live ingest uses, with the row's
  own stored `current_ppl`, tracking the trusted and newest rows exactly as
  ingest does. Rows without an air gap or temperature are left alone.
* The dry run reports: rows whose litres, flags or noise stamp would
  change; the largest litre changes; refill flags gained and lost; and, for
  each refill log entry with litres, the sensor jump nearest it and the
  profile's predicted litres versus the metered litres.
* `--apply` writes the changed columns, then the operator runs
  `rebuild-costs --apply`, `run-job analysis` and the buying job.
* Production procedure: back up the database first (API stopped), dry run,
  owner reviews, then apply.

## Left to the builder

Report formatting, test layout, logging.
