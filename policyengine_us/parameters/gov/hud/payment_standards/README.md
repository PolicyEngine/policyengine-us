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
publish ZIP and county schedules titled 2025, 01/2026, 09/2026 and 01/2027.
`ga_dca_payment_standards.csv` holds every published rate for zero through seven
bedrooms in DCA's
[149-county service area](https://dca.georgia.gov/housing-choice-voucher/housing-choice-voucher/portability).
It leaves out the special-voucher rows for the other ten counties. The lookup
needs both a county FIPS code and a ZIP code, and larger homes use the
seven-bedroom rate.

Each schedule starts in the month in its title. The 2025 title names no month,
so January is inferred. The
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
  [24 CFR 982.505(c)](https://www.law.cornell.edu/cfr/text/24/982.505)).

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
- Decreases in January 2025 are not covered, because the 2024 rates are not
  included.
- The rate follows the size of the home. The rule takes the lower of the rates
  for the home and for the bedrooms on the voucher, which is not an input.
- Families that share a home each get the whole home's rate. The rule limits each
  to its share of the bedrooms (24 CFR 982.617(c)).
- `hud_utility_reimbursement` still compares the year's payment with the year's
  rent, not each month's.
- Local housing authorities inside the 149 counties have their own schedules,
  which are not included.
