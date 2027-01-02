# ZIP code-level HUD payment standards

## What

`zip_code_payment_standards.csv` holds Housing Choice Voucher payment standards
that a public housing authority (PHA) has **published and adopted** at the
ZIP-code level, indexed by `(zip_code, year, bedrooms)`. Because these are the
PHA's adopted standards — already reflecting its chosen point within HUD's
90-110 percent of Fair Market Rent band — they feed `pha_payment_standard`
directly and take precedence over Small Area FMRs and county FMRs.

The model variable `zip_code_payment_standard` reads this CSV; values are
monthly dollars and the variable multiplies by 12. Bedrooms above the published
maximum add 15 percent of the top value per additional bedroom. A single-room
occupancy unit uses 75 percent of the zero-bedroom value (24 CFR 982.604(a)).

## Scope today

- **Texas — TDHCA**: the Texas Department of Housing and Community Affairs
  administers the Housing Choice Voucher program in counties without their own
  local housing authority. The bundled schedule is TDHCA's 2025 payment
  standards covering 284 ZIP codes across 34 counties (the suburban/rural ring
  around the major metros, plus Waco and scattered central Texas).
- **Texas — Houston Housing Authority (HHA)**: Houston is not a mandatory-SAFMR
  metro, so HHA sets its own SAFMR-informed tiered schedule (effective
  2025-01-01). ZIP codes map to five tiers (A-1, A-2, B, C, D); in this edition
  the two A tiers share one set of amounts (e.g. 2BR $1,628) and B/C/D share a
  lower set (2BR $1,357). The bundled schedule covers 146 Houston ZIPs; 9 ZIPs
  that HHA only partially covers are already in the TDHCA rows and keep their
  TDHCA values.

The mandatory-SAFMR metro cores (Dallas, Tarrant, Bexar, Beaumont-Port Arthur)
are instead covered ZIP-by-ZIP via the Small Area FMRs in
`../fmr/small_area_fair_market_rents.csv`. Other states' published PHA schedules
can be appended to the same CSV.

## Year coverage

Both bundled sources hold their **2025 schedule year only**, and
`nearest_payment_standard_year` therefore resolves period 2026 to the 2025
standards. This forward-imputation is intentional, not a missing-data gap:
as of 2026-07-06 neither PHA has adopted a distinct 2026 schedule.

- **TDHCA** publishes HCV payment standards annually; the latest posted on its
  Section 8 resources page is "2025-Payment Standard-HCV" (files run 2023, 2024,
  2025). No 2026 file exists (`26-HCV-PaymentStandards.pdf` and variants
  404).
- **Houston HHA (Housing Alliance HTX)** posts a "Payment Standards for 2026"
  PDF, but it is explicitly **Effective 01/01/2025** and its tier amounts and
  ZIP-to-tier assignments are identical to the 2025 schedule already bundled
  (verified: 0 differences across the 144 shared ZIPs, Tier A 2BR $1,628 /
  Tier D 2BR $1,357 unchanged). It is a re-titled carry-forward of the
  2025-effective schedule, not a new vintage.

Encoding a duplicate 2026 block would fabricate a distinct fiscal-year vintage
that neither PHA has published, so period 2026 continues to resolve to the
2025 rows. Add a real 2026 block once either PHA adopts new-dollar 2026
standards with a 2026 effective date.

## Schema

| column | type | meaning |
|---|---|---|
| `county` | str | county name (provenance only; lookup is by ZIP) |
| `zip_code` | str | five-digit ZIP code |
| `year` | int | schedule year |
| `bedrooms` | int | 0 through 6 |
| `value` | float | monthly payment standard in current-year dollars |

## Source

- TDHCA Section 8 Housing Choice Voucher program:
  <https://www.tdhca.texas.gov/programs/housing-choice-voucher-section8-housing>
- TDHCA Section 8 resources (payment-standard PDFs by year):
  <https://www.tdhca.texas.gov/section-8-resources>
- "2025-Payment Standard-HCV" schedule (TDHCA, published 2025-01-24):
  <https://www.tdhca.texas.gov/sites/default/files/section-8/docs/25-HCV-PaymentStandards.pdf>
  (retrieved 2026-07-06; latest published).
- Houston Housing Authority (Housing Alliance HTX) Payment Standards and ZIP
  code list, effective 2025-01-01:
  <https://web.archive.org/web/20251109130455/https://housingforhouston.com/residents/housing-choice-voucher/payment-standards/>
  and the "Payment Standards for 2026" PDF (Effective 01/01/2025) linked from
  <https://www.alliancehtx.org/landlords> (both retrieved 2026-07-06).
- Regulatory citation: 24 CFR §982.503 (HCV payment standards, 90-110 percent
  of the applicable FMR).

## Georgia Department of Community Affairs

The [DCA participant documents](https://dca.georgia.gov/housing-choice-voucher/participants/participant-info-documents-downloads)
publish ZIP and county schedules titled 2024, 2025, 01/2026, 09/2026 and 01/2027.
`ga_dca_payment_standards.csv` holds the rates for DCA's
[149-county service area](https://dca.georgia.gov/housing-choice-voucher/housing-choice-voucher/portability).
It leaves out the special-voucher rows for the other ten counties. The lookup
needs both a county FIPS code and a ZIP code. The schedules cover zero through
seven bedrooms, and larger homes use the seven-bedroom rate. The 2024 schedule
ends at six bedrooms, so larger homes use HUD's published rent that year.

The [2024 schedule](https://dca.georgia.gov/document/fact-sheets/dca-2024-payment-standards/download)
gives one rate per county, or one per ZIP code in 20 metro Atlanta counties:

- A county's single rate is repeated for each ZIP code in its later schedules.
- For ten county and ZIP combinations missing in 2024, the model uses the rate
  DCA published for that ZIP in another county.
- Five later ZIP codes are not in the 2024 schedule and have no 2024 rate: 30251
  and 30289 in Coweta County, 30213 in Fayette, 30360 in Gwinnett and 30058 in
  Rockdale.
- Rates are kept as published, including a few that fall as the home gets larger.
  Worth County's is $939 for zero bedrooms and $846 for one. A studio there gets
  $846, because DCA's smallest voucher has one bedroom (2025 plan, PDF page 146)
  and the rule takes the lower rate.

Each schedule starts in the month in its title. DCA confirms
[September 1, 2026](https://dcaga.zendesk.com/hc/en-us/articles/48257264279053-Payment-Standard-Update)
and [January 1, 2027](https://dca.georgia.gov/housing-choice-voucher/housing-choice-voucher/hcv-administration-office-locations-hours/hcv).
The 2024 and 2025 titles name no month, so January is inferred for both:

- **2024:** DCA's 2022 and 2023 schedules started on January 1. Federal rules also
  gave DCA until January 1, 2024 to replace rates outside the range that HUD's new
  rents allowed (24 CFR 982.503(b)).
- **2025:** the same rule points to January 1, 2025, but the start may be later.
  DCA's file was created on January 21 and last saved on April 21, 2025. Georgia's
  behavioral health agency says that DCA cut its rates
  ["in 2025"](https://ghvp.zendesk.com/hc/en-us/articles/360052565574), and it
  matched the cut in
  [guidance dated May 30, 2025](https://ghvp.zendesk.com/hc/en-us/articles/41065581771031).
  A later start would raise or lower rates for new contracts in early 2025, and
  families would keep higher 2024 rates for longer in 2027.

The
[DCA Administrative Plan](https://dca.georgia.gov/document/document/administrative-plan-122026/download#page=262)
(PDF pages 262-263 and 559) leaves each effective date to the update itself.
The January 2027 schedule stays in use for later years.

The September 2026 rates are exactly 10 percent below the January 2026 rates for
zero through four bedrooms, and within $1 of that for five through seven.

`pha_payment_standard` and `ga_dca_payment_standard` give the published rate for
the home. `ga_dca_family_payment_standard` gives the rate for each family (SPM
unit) in it:

- A family that does not report housing assistance gets the current schedule, as
  a new contract would.
- A family that sets `receives_housing_assistance` keeps the highest rate
  replaced in the past two years, because DCA keeps a family under contract at
  its earlier rate for two years after a decrease (plan, PDF pages 262-263, and
  [24 CFR 982.505(c)](https://www.law.cornell.edu/cfr/text/24/982.505)). DCA's
  [2025 plan](https://dca.georgia.gov/document/plans/2025-admin-plan/download#page=187)
  (PDF pages 187 and 303) still ended the earlier rate at the second annual
  reexamination. The federal two-year rule governs instead.

`hud_max_subsidy` and `hud_hap` compare that rate with the rent and the tenant
payment in each month, then add up the year. An entered `pha_payment_standard`
replaces the DCA schedule.

Simplifications:

- The contract is assumed to start before any decrease. A family that signed,
  moved or replaced its contract after one gets too high a rate here.
- The earlier rate ends after exactly two years. The 12 months' notice and the
  family's reexamination date are not checked.
- Rates change when the schedule changes, not at the family's next annual
  reexamination.
- Decreases in January 2024 are not covered. Decreases before
  [December 3, 2024](https://www.govinfo.gov/content/pkg/FR-2024-05-07/pdf/2024-08601.pdf#page=1)
  reached a family at its
  [second regular reexamination](https://dca.georgia.gov/document/plans/proposed-2023-admin-plan/download#page=169),
  and that date is not an input. The 2023 rate was above both the 2024 and 2025
  rates in about 3 percent of the rows for 2025.
- The rate follows the size of the home. The rule takes the lower of the rates
  for the home and for the bedrooms on the voucher, which is not an input.
- For a newer contract or a smaller voucher, enter the family's own rate as
  `ga_dca_family_payment_standard`, by month or as the year's total.
- Families that share a home each get the whole home's rate. The rule limits each
  to its share of the bedrooms (24 CFR 982.617(c)).
- `hud_utility_reimbursement` still compares the year's payment with the year's
  rent, not each month's.
- Local housing authorities inside the 149 counties have their own schedules,
  which are not included.
