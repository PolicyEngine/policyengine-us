# CBO Social Security baseline by beneficiary type

CBO's February 2026 baseline tables for Old-Age and Survivors Insurance (`oasi/`, CBO 51308) and Disability Insurance (`di/`, CBO 51307), 2025 through 2036: outlays, beneficiaries on December 31 and average monthly benefits by beneficiary type, plus disabled-worker awards and exits.

They are calibration and check series: beneficiary counts by type can be scored as predictions or used as weight targets, and average benefits by type check projected amounts. Nothing in policyengine-us reads them yet. `calibration/gov/cbo/social_security.yaml` stays the total that uprates reported benefits.

A key of YYYY-01-01 is fiscal year YYYY for outlays, December 31 of YYYY for beneficiaries and average benefits, and calendar year YYYY for disabled-worker flows.

`tools/per_capita_uprating.py` treats every path under `calibration.gov.cbo.` as a national total and would divide it by population. The counts and averages here are not national totals, so they must not become uprating paths until that classification excludes them.
