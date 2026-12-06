# A rise after a sensor gap must be delivery sized

Date: 2026-12-06. Status: agreed with the owner.

## Problem

The sanity bound suppresses readings whose level moves more than physically
possible. A level rise is let through without checking once the sensor has been
quiet for more than `SANITY_BOUND_MAX_GAP_HOURS` (1.25 h), on the theory that a
delivery could land while the sensor is offline.

On 2026-12-06 the tank (just brimmed, about 1,160 L, air gap 17 cm) missed two
broadcasts (04:15 to 05:45, 1.5 h). The next reading was a near the top
multipath echo, air gap 0 cm (1,250 L). Because of the gap it was trusted. It
became the baseline, so the true readings that followed (about 1,160 L) looked
like an impossible drop and were suppressed: the dashboard stuck at brim full.

## Change

After a gap, a rise that breaks the bound is trusted only when it is delivery
sized: at least `detection.confirmed_refill_min_l` (default 300 L; minimum
order is 500 L). Smaller rises that break the bound are suppressed whatever the
gap, the same as drops.

* `ingest/recalc.py::process`: the gap release needs
  `curr_raw - prev_raw >= confirmed_refill_min_l`.
* `analysis/noise_reset.py`: the same rule in its replay (it reads
  `detection.confirmed_refill_min_l`).
* A rise within the bound is unchanged. The existing "confirmed refill" path
  (a suppressed rise held by the next reading) is unchanged.

## Data repair

After deploy: back up the DB, `rebuild-history` dry run (expect the 2026-12-06
05:45 and 06:15 rows to gain the noise stamp and the later rows near 1,160 L
to lose it), apply with the owner's go ahead, then `rebuild-costs --apply`,
analysis and buying.

## Out of scope

* Recalibrating the top of `tank.profile` (the post fill drop rate looks too
  steep). Separate job.
* A special rule for air gap 0. The size rule covers it: a real fill to the
  brim from a low level is still a delivery sized rise.
