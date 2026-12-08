# CBO Social Security baseline by beneficiary type

CBO's February 2026 baseline tables for Old-Age and Survivors Insurance (`oasi/`, CBO 51308) and Disability Insurance (`di/`, CBO 51307), 2025 through 2036: outlays, beneficiaries on December 31 and average monthly benefits by beneficiary type, plus disabled-worker awards and exits.

They are for scoring only. Beneficiary counts by type are scored as predictions and are never weight targets, and average benefits by type check projected amounts. Nothing in policyengine-us reads them yet. `calibration/gov/cbo/social_security.yaml` stays the total that uprates reported benefits.

Outlays by type are not count times average benefit by type. In these tables, fiscal 2026 outlays divided by 12 x (mean of the December 2025 and 2026 counts) x (mean of the two December average benefits) give 1.72 for aged widow(er)s, 1.73 for spouses and 0.92 for retired workers. That pattern fits outlays that book a dually entitled person's excess benefit (the part of a spouse or widow(er) benefit above the person's own retired-worker benefit) to the spouse or widow(er) line, while a survey records the whole benefit as one amount. So never factor or score a survey component against outlays by type; use counts, and count times average, by type.

CBO's tables label every year, 2025 included, as baseline projections. The December 2025 counts and averages are therefore CBO projections; for scoring, SSA's December 2025 outturn supersedes them once published.

A key of YYYY-01-01 is fiscal year YYYY for outlays, December 31 of YYYY for beneficiaries and average benefits, and calendar year YYYY for disabled-worker flows.

`tools/per_capita_uprating.py` treats every path under `calibration.gov.cbo.` as a national total and would divide it by population. The counts, averages and flows here are not national totals: each carries `national_total: false` in its metadata, and they must not become uprating paths until a classifier reads that marker. A test checks the marker and that nothing in the package reads these series.
