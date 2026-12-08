# CBO Social Security baseline by beneficiary type

CBO's February 2026 baseline tables for Old-Age and Survivors Insurance (`oasi/`, CBO 51308) and Disability Insurance (`di/`, CBO 51307), 2025 through 2036. For OASI: outlays, beneficiaries on December 31 and average monthly benefits, each by beneficiary type. For DI: outlays by spending category (regular benefits, retroactive benefits, and vocational rehabilitation and other), beneficiaries on December 31 and average monthly benefits by beneficiary type, and disabled-worker awards and exits.

They are for scoring only. Beneficiary counts by type are scored as predictions and are never weight targets, and average benefits by type check projected amounts. Nothing in policyengine-us reads them yet. `calibration/gov/cbo/social_security.yaml` stays the total that uprates reported benefits.

OASI outlays by type are not count times average benefit by type. In these tables, fiscal 2026 outlays divided by (12 x the mean of the December 2025 and December 2026 counts x the mean of the two December average benefits) give 1.7163 for aged widow(er)s, 1.7273 for spouses and 0.9167 for retired workers. One hypothesis, which these tables do not establish, is that CBO books a dually entitled person's excess benefit (the part of a spouse or widow(er) benefit above the person's own retired-worker benefit) to the spouse or widow(er) line, while a survey records the whole benefit as one amount. Whatever the cause, never factor or score a survey component against outlays by type; use counts, and count times average, by type.

CBO's tables label every year, 2025 included, as baseline projections. The December 2025 counts and averages are therefore CBO projections; for scoring, SSA's December 2025 outturn supersedes them once published.

A key of YYYY-01-01 is fiscal year YYYY for outlays, December 31 of YYYY for beneficiaries and average benefits, and calendar year YYYY for disabled-worker flows.

`tools/per_capita_uprating.py` treats a path under `calibration.gov.cbo.` as a national total, divided by population when something uprates by it, unless the series carries `national_total: false` in its metadata. The counts, averages and flows here carry it; the outlays, which are dollar totals, do not. Building the system rejects any variable or parameter that uprates by a marked series, and dataset extension rejects any column that does. Tests check the marker, those rejections, and that nothing in the package outside its tests names these series.
