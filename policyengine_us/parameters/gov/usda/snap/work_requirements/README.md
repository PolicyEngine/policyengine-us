# SNAP work requirements coverage

This document records which SNAP work-requirement rules are modeled in
PolicyEngine US, which are partially modeled, and which are pending, on a
rule-by-rule and state-by-state basis. It covers general work registration
(7 CFR 273.7), the Able-Bodied Adult Without Dependents (ABAWD) time limit
(7 CFR 273.24), and the HR1/OBBBA changes (P.L. 119-21, Section 10102(a),
(b), and (c), effective 2025-07-04).

Maintenance: this document and the accompanying coverage tests
(`policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/work_requirements/state_coverage.yaml`)
must be updated as the child issues of
[#8820](https://github.com/PolicyEngine/policyengine-us/issues/8820)
([#8821](https://github.com/PolicyEngine/policyengine-us/issues/8821)–[#8824](https://github.com/PolicyEngine/policyengine-us/issues/8824))
land.

## Rule-by-rule coverage

| Rule | Status | Notes |
| --- | --- | --- |
| General work registration age exemptions (under 16, 60 and older) — 7 CFR 273.7(b)(1)(i) | Modeled | `meets_snap_general_work_requirements` |
| General work registration exemption for working 30 hours weekly or earning the federal minimum wage times 30 hours — 7 U.S.C. 2015(d)(2)(E), 7 CFR 273.7(b)(1)(vii) | Modeled | `is_snap_work_registration_exempt_employed` compares weekly hours and earnings averaged over 52 weeks with `gov.usda.snap.work_requirements.general.weekly_hours_threshold` and that threshold times `gov.dol.minimum_wage`. When SNAP counts wages by month, it also tests the month's pay over 4.3 weeks. With complete wage entries for the worker, it estimates weekly hours from the month's share of wages, between the yearly average and usual weekly hours. Setting `gov.simulation.snap_work_tests_average_over_year` to false switches to usual hours and earnings per week worked |
| General exemptions: disability, care of child under 6, care of incapacitated person — 7 CFR 273.7(b)(1)(ii), (iv) | Modeled | Shared between general and ABAWD checks |
| Non-age work registration exemptions: student enrollment, unemployment compensation receipt — 7 CFR 273.7(b)(1)(v), (viii) | Modeled | `is_snap_work_registration_exempt_non_age` uses months with positive unemployment pay when SNAP accepts the entries and `weeks_unemployed` or `unemployment_compensation_months` gives fewer than 12 months. Otherwise `is_receiving_unemployment_compensation` allocates one block per year, covering all 12 months for recipients with neither entry. The block starts in `unemployment_compensation_start_month`: a dataset may store it (one without the column still hashes `person_id` for now), and a household situation may supply it or otherwise follows the person's position in the household, so every axis copy of a household matches |
| Non-age work registration exemptions: TANF-complying, drug or alcohol treatment participants, unemployment compensation applicants not yet receiving — 7 CFR 273.7(b)(1)(iii), (v), (vi) | Partially modeled | `is_snap_work_registration_exempt_non_age` consumes the input variables `is_complying_with_tanf_work_requirements` (gated on TANF enrollment), `is_in_substance_use_treatment_program` and `has_applied_for_unemployment_compensation`; they default to false unless supplied, and no Microcosm US stage produces them (data parity is tracked in [PolicyEngine/microcosm#248](https://github.com/PolicyEngine/microcosm/issues/248)). For the ABAWD time limit, `meets_snap_work_requirements_person` takes a parent in a family with a TANF cash grant to comply, unless `is_tanf_work_requirement_noncompliant` is true. In Arkansas the person must also belong to the TEA unit that month |
| ABAWD work requirement of 20 hours a week averaged monthly, defined as 80 hours a month — 7 CFR 273.24(a)(1)(i) | Modeled | `meets_snap_abawd_work_requirements` compares average weekly hours (worked plus work program) times 52 / 12 with `gov.usda.snap.work_requirements.abawd.monthly_hours_threshold`. The yearly average (`snap_work_requirement_weekly_hours`) is the minimum. When SNAP counts wages by month and the worker entered all twelve months or a yearly default, the model estimates hours from each paid month's share of wages, up to usual weekly hours. If the weeks worked cover all paid months at 52 / 12 weeks each, a month with at least three quarters of their average wages counts as full |
| ABAWD age exemption brackets, including the HR1 change of the upper bound from 55 to 65 — 7 U.S.C. 2015(o)(3)(A) | Modeled | `gov.usda.snap.work_requirements.abawd.age_threshold.exempted` |
| ABAWD dependent-child age threshold, including the HR1 change from 18 to 14 — 7 U.S.C. 2015(o)(3)(C) | Modeled | `gov.usda.snap.work_requirements.abawd.age_threshold.dependent` |
| Removal of pre-HR1 homeless and veteran ABAWD exemptions | Modeled | Applied where HR1 is in effect via `is_snap_abawd_hr1_in_effect` |
| Pregnancy exemption — 7 U.S.C. 2015(o)(3)(E) | Modeled | Uses the `is_pregnant` input variable |
| Indian, Urban Indian, and California Indian ABAWD exemption — 7 U.S.C. 2015(o)(3)(F)-(G) | Partially modeled | `is_snap_abawd_indian_exempt` is consumed by the ABAWD formula but is an input variable with no formula; it defaults to false unless supplied |
| ABAWD area waiver criteria, including the HR1 removal of the lack-of-sufficient-jobs criterion — P.L. 119-21, Section 10102(b); 7 U.S.C. 2015(o)(4) | Modeled | Dated waiver geography in `gov.usda.snap.work_requirements.abawd.waived_states` and `gov.usda.snap.work_requirements.abawd.waived_counties`, which record FNS approvals at county grain from 2024-11-01, using the federal approval letters, the Alaska Division of Public Assistance FAQ for Alaska's good-faith exemption, and MDHHS guidance for Michigan's FY2027 waiver (sub-county areas are not modeled; see the `waived_counties` README). 7 CFR 273.24(f) has not yet been conformed to P.L. 119-21. The pre-OBBBA counterfactual is available through `gov.usda.snap.work_requirements.abawd.hr1_waiver_criteria.in_effect`: false approximates the pre-enactment criteria by freezing the 2025-07-03 geography (no criterion is evaluated), so every area waived on 2025-07-03 stays waived afterward, in every state, independent of `is_snap_abawd_hr1_in_effect`. True never removes a listed waiver (the Minnesota and North Dakota waivers stay listed through 2026-06-30, as reinstated by the USDA February 26, 2026 memorandum). The switch changes only waiver geography; a full pre-OBBBA ABAWD run also sets `gov.usda.snap.work_requirements.abawd.in_effect` and `gov.states.{ca.cdss,hi.dhs,ak.dpa}.snap.work_requirements.abawd.hr1_in_effect` to false. The counterfactual's limits are listed in the header of that parameter file |
| ABAWD time limit suspension, April 2020 through June 2023 — P.L. 116-127, Section 2301(a) and (b) | Modeled | `gov.usda.snap.work_requirements.abawd.time_limit_suspended`; the input `is_snap_abawd_offered_program_noncompliant` keeps the limit for a person who does not comply with a program the State offers and defaults to false. The count restarts at zero for everyone in July 2023. |
| ABAWD three countable months in 36 — 7 U.S.C. 2015(o)(2), 7 CFR 273.24(b), (e) | Partially modeled | Enter `snap_abawd_countable_months_used` for each person and year as of January 1 under the State’s clock. The model counts subsequent months of receipt. Blank or -1 assumes three used, with exceptions: none for a person whom the limit didn’t cover in January because of age, a child, an area waiver or an exception that P.L. 119-21 ended, only the months since an area waiver that ended in October–December, none in July–December 2023, and none from the month in which a State’s own 36-month period starts through December of that year (`gov.usda.snap.work_requirements.abawd.fixed_period_start_states`, eight States). The next January a blank means three used again, which gives a Georgian $0 for 2027. Age alone gives none only if the limit’s ages in October of the year before left the person out too, so somebody who turned 53 in January 2024 or 55 in January 2025 keeps three. A work registration exemption in January, such as unemployment pay, keeps three, and so does Alaska’s exemption window in Anchorage, because the limit covered most adults there from August to October 2025. Such pay doesn't keep three for a parent whose child was under the age limit in January. Months without wages keep the yearly average hours, so the model can miss a job ending in June even when SNAP counts wages by month. The model misses the additional three consecutive months after regaining eligibility and months expiring during the year in other States. It counts a prorated application month as full, leaving new applicants one month short. The assumption of none can be too low: homeless people, veterans and former foster youth may have used July and August 2023, a few counties had no waiver in months before their latest one, and somebody may have moved from a county without one. The months since a waiver ended are too many for somebody who got no SNAP then. Enter the count if it is known. |
| Qualifying work-program participation or hours counting toward the ABAWD requirement — 7 CFR 273.24(a)(1)(ii)-(iv) | Partially modeled | `weekly_snap_work_program_hours` and `is_snap_workfare_participant` are consumed by `meets_snap_abawd_work_requirements` but are input variables that default to zero or false unless supplied; Microcosm US releases list them as documented absent inputs because the CPS ASEC has no work-program item ([PolicyEngine/microcosm#249](https://github.com/PolicyEngine/microcosm/issues/249), closed) |

## State-by-state HR1 ABAWD effective dates

`is_snap_abawd_hr1_in_effect` determines whether the HR1 ABAWD changes apply
to a person, based on their state.

| State(s) | Model behavior | Actual policy | Status |
| --- | --- | --- | --- |
| All states except CA | HR1 in effect from 2025-07-04 (`gov.usda.snap.work_requirements.abawd.in_effect`) | Federal effective date 2025-07-04 | Modeled |
| CA | HR1 in effect from 2026-06-01 (`gov.states.ca.cdss.snap.work_requirements.abawd.hr1_in_effect`, per ACL 25-93) | Delayed implementation to 2026-06-01, and no countable months before then | Modeled; `gov.usda.snap.work_requirements.abawd.no_countable_month_states` lets no month count from February 2026 through May in CA and from January 2026 through June in DC. After that the model counts as if everybody were screened in June. Without an entry for the months used, a person whose area had a waiver through December 2025, as in CA and DC, starts 2026 with none used. Ongoing households are screened at their next recertification |
| HI, AK | HR1 in effect from 2025-07-04 under P.L. 119-21 section 10102, which has no later effective date (`gov.states.hi.dhs.snap.work_requirements.abawd.hr1_in_effect`, `gov.states.ak.dpa.snap.work_requirements.abawd.hr1_in_effect`, kept for counterfactuals) | Both states announced 2025-11-01, the end of the quality-control exclusion period; neither had a good-faith exemption before then | Modeled under the statute; Alaska's (o)(7) window (2025-11-01 to 2027-10-31) is modeled separately |
| AK boroughs with ABAWD waivers | Borough and census-area waivers in `gov.usda.snap.work_requirements.abawd.waived_counties.ak` | Borough-level ABAWD waivers | Modeled; from 2025-11-01 through 2026-10-31 the FY2026 FNS waiver (20 boroughs and census areas) and the 7 U.S.C. 2015(o)(7) good-faith exemption (every area except Anchorage) together keep all 29 non-Anchorage areas waived. From 2026-11-01 through 2027-10-31, the good-faith exemption covers all 29 areas on its own, per the Alaska Division of Public Assistance FAQ (see the `waived_counties` README) |

## Data-dependent input limitations

Several exemption paths depend on input variables that standard survey
microdata do not carry, so household-level results are only as precise as the
supplied inputs:

- `weekly_hours_worked_before_lsr`: usual weekly hours in the weeks worked;
  drives both the 30-hour general and 20-hour ABAWD thresholds through
  `snap_work_requirement_weekly_hours`.
- `weeks_worked`: weeks worked in the year; averages usual hours over the
  year. When it is 0 (not reported), usual hours are used unchanged.
- `employment_income_before_lsr`, `self_employment_income_before_lsr` and
  `sstb_self_employment_income_before_lsr`: drive the 30-hour exemption's
  earnings equivalent.
- `is_snap_abawd_indian_exempt`: no survey source; defaults to false.
- `is_pregnant`: no survey source; defaults to false.
- `is_incapable_of_self_care`: care-of-incapacitated-person exemption.
- `is_homeless` and `is_veteran`: pre-HR1 ABAWD exemptions.
- `is_snap_higher_ed_student` and `unemployment_compensation` (read through
  `total_unemployment_compensation`, which falls back to modeled state
  unemployment insurance when none is reported): non-age work registration
  exemptions.
- `weeks_unemployed`: weeks spent looking for work; sets the months of
  unemployment compensation receipt. When it is 0 (not reported, as on
  ACS-based rows), any receipt exempts the person in all 12 months.
- `unemployment_compensation_start_month`: the calendar month in which that
  block of months starts. A dataset build can assign it to allocate receipt
  across the calendar year. A dataset without the column keeps the start
  month hashed from `person_id` for now. Household situations can supply a
  month or use the 12-month sequence by household position.

Population-level data parity is tracked separately in
[PolicyEngine/microcosm#248](https://github.com/PolicyEngine/microcosm/issues/248).
