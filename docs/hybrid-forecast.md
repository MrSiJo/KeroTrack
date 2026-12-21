# Winter forecast comparison

Keep the normal projection, buying advice, display and alerts unchanged. Opt in
per installation. Capture one immutable pair per local day from the same run.
Use post-installation Nest demand, indoor and outdoor temperatures and settled
oil use. Separate scheduled hot water. Use seven days of forecast temperatures,
blend recent heating with seasonality through day 30 and scale later seasonal
heating by the new boiler fit. Mark fallback runs explicitly.

Compare cumulative litres at 7, 30 and 90 days with the same trimmed tank
levels. Exclude refills, settling periods and gaps. Show sample counts,
absolute error and signed bias. Never select a winner automatically.

## Set up the trial

Leave `projection.hybrid` at `{}` to disable the trial. To enable it, provide
an object with `installed` (ISO installation date), `latitude` and `longitude`
(numbers, approximate town coordinates suffice). The daily forecast sends
only coordinates, dates and model parameters to Open-Meteo. Weather uses the
ECMWF IFS daily mean in Europe/London.

Publish one non-retained JSON message per local hour on the configured Nest
heating topic, alongside the existing retained daily demand. For example:

    {"type":"thermal","hour":"2026-01-01 09:00:00","indoor":19.5,"outdoor":6.2}

Indoor is the mean of available room temperatures. Skip invalid observations.
Each day needs at least 18 hours. Fit up to 120 days starting after installation.
Expected demand uses the recent indoor mean less 4°C for internal gains as the
heating balance point. Estimate litres per hour of demand from clean blocks
of at least a week. This is independent of actual burner firing time.

## Read the comparison

The first daily projection saves predicted cumulative use for the normal
scenario and the trial, plus reserve dates and fit diagnostics. The comparison
on Forecast uses the latest 365 pairs. Actual use is the difference between
two midnight levels, each trimmed by 20% at each end over the preceding day.
It is a calendar-day comparison, even if the job runs later that morning.
An incomplete day (under eight samples or a gap over six hours), a delivery
day or the five days after it break the sequence. Fuel readings remain raw
for detection. Fallback pairs are visible but excluded from both error totals.
Late delivery records can invalidate a score. Bias is forecast minus measured
litres. Rolling windows overlap, so scored counts are not independent weeks.
