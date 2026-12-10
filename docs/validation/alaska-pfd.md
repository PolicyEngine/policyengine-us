# Alaska Permanent Fund Dividend in model comparisons

PolicyEngine automatically calculates `ak_permanent_fund_dividend` and
`ak_energy_relief` for each person who lives in Alaska, holds one of the
immigration statuses in the dividend statute, and takes up the dividend. These
amounts are calculated benefits, rather than imputed income or fixed default
inputs. PolicyEngine cannot resolve the statute's other tests from its inputs:
an application, residence on the application date and during all of the prior
calendar year, 72 consecutive hours of presence in the prior two years,
allowable absences, Selective Service compliance, or a felony sentence or
conviction-based incarceration during that year. `is_incarcerated` records no
conviction and does not tie to that year, so it does not affect the dividend.
Supplying wages and other known income does not disable either calculation.

The regular PFD is included in federal gross income for nondependent people.
A dependent child's PFD is not automatically added to the parent's adjusted
gross income (AGI). Tax-unit membership alone does not determine dependent
status; supply explicit roles or dependent status when constructing a household.
The regular dividend appears on [2022 Schedule 1, line
8g](https://www.irs.gov/pub/irs-prior/f1040s1--2022.pdf#page=1).

## Who receives the dividend

`ak_permanent_fund_dividend_eligible` applies the status test in [AS
43.23.005(a)(5)](https://www.akleg.gov/basis/statutes.asp#43.23.005): a citizen,
an alien lawfully admitted for permanent residence, a refugee, or an asylee.

In *State v. Andrade*, 23 P.3d 58 (Alaska 2001), the Alaska Supreme Court held
that the state phrase does not incorporate the federal definition: an alien must
be legally present and able to form the intent to remain in Alaska. In [15 AAC
23.154(a)](https://www.akleg.gov/basis/aac.asp#15.23.154), the Department of
Revenue applies that reading to a status under 8 U.S.C. 1101 to 1189 that lets
the alien adopt the United States as their domicile. The department lists
immigrants, nonimmigrants whose status requires no foreign residence, people on
indefinite parole, and conditional permanent residents. PolicyEngine has no
status for the last three, so code them as `LEGAL_PERMANENT_RESIDENT`. Under 15
AAC 23.154(b) and (d), a person whose status requires a foreign residence fails,
and a limited-stay nonimmigrant fails the residence test until they take a
significant step toward a permanent or indefinite status. On its [immigration
page](https://pfd.alaska.gov/eligibility/immigration), the department's
Permanent Fund Dividend Division also describes paths for US nationals and
Compact of Free Association migrants. PolicyEngine has no status for those
either, so code a person the Division accepts as `LEGAL_PERMANENT_RESIDENT`.

PolicyEngine leaves the other values of `immigration_status` out:

- `PAROLED_ONE_YEAR` does not say a parole runs indefinitely. In [OAH No.
  25-3180-PFD](https://aws.state.ak.us/OAH/Decision/Display?rec=7350), an
  administrative law judge upheld the Division's denial of a 2025 dividend to a
  fixed-term parolee.
- `TPS` (8 U.S.C. 1254a) and `DEPORTATION_WITHHELD` (8 U.S.C. 1231(b)(3)) fall
  outside 8 U.S.C. 1101 to 1189, and a person coded `DACA` holds no status under
  those sections. A TPS holder might meet *Andrade*'s test alone, but the court
  did not address TPS, and PolicyEngine follows the regulation's range.
- A person coded `UNDOCUMENTED` lacks the legal presence the court required in
  *Andrade*.
- `CUBAN_HAITIAN_ENTRANT` and `CONDITIONAL_ENTRANT` do not say whether the person
  may adopt the United States as their domicile.

Alaska tests the status a person holds during the qualifying year and on the
application date (15 AAC 23.154(e)), and under 15 AAC 23.154(c) an alien's
qualifying year starts on January 1 after the person gains the status.
PolicyEngine has no status history, so it reads the status for the dividend year.

`takes_up_ak_permanent_fund_dividend_if_eligible` covers the statute's other
tests and anyone who does not apply. It defaults to true, so a household
calculation pays every eligible Alaska resident unless an input says otherwise.
Set it to false for a person Alaska did not pay. Both variables gate
`ak_energy_relief` as well, because Alaska pays energy relief as part of the
dividend ([sec. 13, ch. 34, SLA
2026](https://www.akleg.gov/PDF/34/Bills/HB0263Z.PDF#page=84)).

### Children under one

A child born during the dividend year cannot receive that year's dividend. The
child fails AS 43.23.005(a)(3), and under (c) only children born in the two
calendar years before the dividend year qualify. The Division [takes
applications](https://pfd.alaska.gov/application/applying-for-a-child) for a child
"born on or before December 31st of the qualifying year." A child born during the
qualifying year qualifies only under (c), and only through a parent eligible for
that dividend. `ak_permanent_fund_dividend_eligible` tests the child's own
status, not a parent's eligibility.

PolicyEngine cannot identify a child born during the dividend year from `age`,
because a child aged 0 may have a birth date in either calendar year. Populace
takes `age` from the CPS ASEC, which the Census Bureau [conducts in February,
March and
April](https://www.census.gov/topics/income-poverty/poverty/guidance/surveys-programs.html),
recording each person's age [as of the survey
date](https://www.census.gov/programs-surveys/cps/technical-documentation/subject-definitions.html).
In each survey, the Bureau asks about income in the year before, which Populace
records as `source_year`. Of the people aged 0 in Populace's 2024 Alaska records,
74% come from the 2023 survey. If each record keeps its own survey date, 92% to
96% of them have birth dates in 2022 or 2023 and can qualify under (c). If every
survey fell in the dividend year instead, 71% to 87% could. The ranges run from
mid-February to mid-April interviews. `birth_year`, which subtracts `age` from
the year, would put all of them in the dividend year. So the model pays a
resident aged 0 unless the take-up input says otherwise. Set that input to false
for a child born during the dividend year, or for a child born during the
qualifying year who has no eligible parent.

### Recipients in microsimulation

Populace does not set `takes_up_ak_permanent_fund_dividend_if_eligible` yet, so
the default microsimulation pays everyone who passes the status test: 730,150
people for 2024, against the [624,489 applications Alaska
paid](https://pfd.alaska.gov/division-info/summary-of-dividend-applications-payments)
for that dividend year. The Microcosm data pipeline can close that gap by setting
the flag from reported receipt and Alaska's paid count; see
[microcosm issue 1551](https://github.com/PolicyEngine/microcosm/issues/1551).
The microsimulation has no inputs before its 2024 base year, so it cannot report
recipients for earlier years.

## Override calculated payments

Supply either variable as an input on the person to replace its calculated
amount. Overriding only `ak_permanent_fund_dividend` leaves energy relief in
place. To exclude both transfers from a controlled comparison, set
`takes_up_ak_permanent_fund_dividend_if_eligible` to false or set both payments
to zero, for **every person**. Overriding only tax-unit AGI leaves the underlying
person income and benefit amounts unchanged.

This complete situation retains Alaska residence while excluding both payments:

```yaml
people:
  person:
    age: {2022: 40}
    employment_income: {2022: 50000}
    ak_permanent_fund_dividend: {2022: 0}
    ak_energy_relief: {2022: 0}
tax_units:
  tax_unit:
    members: [person]
households:
  household:
    members: [person]
    state_code: {2022: AK}
```

With only the two payment inputs removed, this person's calculated 2022 regular
PFD is \$2,622, energy relief is \$662, and federal AGI is \$52,622. With both inputs
set to zero as above, federal AGI is \$50,000.

## Amounts by year

PolicyEngine sets `gov.states.ak.dor.permanent_fund_dividend` and
`gov.states.ak.dor.energy_relief` to what Alaska paid each eligible person in
each year from 2015, the first year it models:

| Year | Dividend | Energy relief | Source |
|---|---|---|---|
| 2015 | \$2,072 | \$0 | [PFD Division summary table](https://pfd.alaska.gov/division-info/summary-of-dividend-applications-payments); [2019 annual report](https://pfd.alaska.gov/docs/permanentfunddividendlibraries/annual-reports/2019-pfd-annual-report.pdf#page=24) |
| 2016 | \$1,022 | \$0 | Summary table; 2019 annual report |
| 2017 | \$1,100 | \$0 | Summary table; 2019 and [2021](https://pfd.alaska.gov/docs/permanentfunddividendlibraries/annual-reports/2021-pfd-annual-report---final.pdf#page=24) annual reports |
| 2018 | \$1,600 | \$0 | Summary table; 2019 and 2021 annual reports |
| 2019 | \$1,606 | \$0 | Summary table; 2019 and 2021 annual reports |
| 2020 | \$992 | \$0 | Summary table; 2021 annual report |
| 2021 | \$1,114 | \$0 | Summary table; 2021 annual report |
| 2022 | \$2,622 | \$662 | [Alaska DOR release 23-002](https://dor.alaska.gov/docs/default-source/press-releases/2023_02_17-dor-response-to-irs-guidance-on-2022-pfd.pdf) (Alaska paid \$2,621.81 and \$662.19) |
| 2023 | \$1,312 | \$0 | [2023 annual report](https://pfd.alaska.gov/docs/permanentfunddividendlibraries/annual-reports/2023-pfd-annual-report.pdf#page=3) |
| 2024 | \$1,403.83 | \$298.17 | [Alaska DOR release 24-005](https://dor.alaska.gov/department-of-revenue/news-detail/2024/09/19/department-of-revenue-announces-2024-permanent-fund-dividend-amount-and-energy-relief) |
| 2025 | \$1,000 | \$0 | [Sec. 25(d), ch. 10, SLA 2025](https://www.akleg.gov/PDF/34/Bills/HB0053Z.PDF#page=89); [Alaska DOR release 25-004](https://dor.alaska.gov/department-of-revenue/news-detail/2025/09/22/department-of-revenue-announces-2025-permanent-fund-dividend-amount) |
| 2026 | \$1,000 | \$200 | [Sec. 18(d)](https://www.akleg.gov/PDF/34/Bills/HB0263Z.PDF#page=87) and [sec. 13](https://www.akleg.gov/PDF/34/Bills/HB0263Z.PDF#page=84), ch. 34, SLA 2026; [Alaska DOR release 26-004](https://dor.alaska.gov/department-of-revenue/news-detail/2026/09/28/department-of-revenue-announces-2026-permanent-fund-dividend-amount) |

Alaska sets each year's dividend in its budget and adds energy relief only in
years when it appropriates a one-time payment. It has set no dividend and
appropriated no energy relief for 2027 or later. From 2027, PolicyEngine carries
the 2026 dividend of \$1,000 forward and sets energy relief to zero. To model
amounts that Alaska sets later, supply either variable as an input.

## The 2022 regular dividend and energy relief split

Alaska paid \$3,284 in total: \$2,621.81 of regular PFD and \$662.19 of supplemental
energy relief. PolicyEngine rounds these 2022 components to \$2,622 and \$662,
respectively. Putting the full \$3,284 in `ak_permanent_fund_dividend` would mix
the components and increase the modeled taxable amount. The split is described
in [Alaska DOR's February 17, 2023
release](https://dor.alaska.gov/docs/default-source/press-releases/2023_02_17-dor-response-to-irs-guidance-on-2022-pfd.pdf).

## Energy relief in federal gross income

`taxable_ak_energy_relief` holds the part of `ak_energy_relief` in federal gross
income, and `gov.irs.gross_income.ak_energy_relief_excluded` sets that part by
year.

The model leaves the 2022 program's payment out. This follows [IRS IR-2023-23,
including its Alaska
footnote](https://www.irs.gov/newsroom/irs-issues-guidance-on-state-tax-payments-to-help-taxpayers):
the IRS said it would not challenge exclusion of the supplemental energy
payment, while the regular PFD remained taxable. This was a 2022 administrative
nonchallenge policy, rather than a statutory determination for every recipient.
An exclusion under IRC 139 depends on a qualifying disaster and the connection
between the payment and that disaster; see [Notice 2023-56, section
3.04](https://www.irs.gov/pub/irs-drop/n-23-56.pdf#page=6). This model convention
does not establish those facts.

The model also leaves out a payment from the 2022 program that a recipient got
in 2023. In
[section 4.03 of Notice 2023-56](https://www.irs.gov/pub/irs-drop/n-23-56.pdf#page=13),
the IRS addresses the 2022 programs that the news release covered. It lets a
taxpayer who got nothing under such a program in 2022 exclude a payment that
they got under it in 2023. It repeats the rule in
[Publication 525 for 2023](https://www.irs.gov/pub/irs-prior/p525--2023.pdf#page=37).

Alaska paid the 2022 program's energy relief as part of
[one \$3,284 disbursement per eligible Alaskan](https://dor.alaska.gov/docs/default-source/press-releases/2023_02_17-dor-response-to-irs-guidance-on-2022-pfd.pdf),
so a recipient who got it in 2023 got nothing under the program in 2022. Alaska
paid the \$1,312 dividend for 2023 from the dividend fund's balance and the
Permanent Fund's earnings, with no energy relief
([PFD Division annual report for 2023](https://dor.alaska.gov/docs/permanentfunddividendlibraries/annual-reports/2023-pfd-annual-report.pdf?sfvrsn=6f6d9c6c_1#page=4),
page 4). It paid the relief that the Legislature
[added in 2023](https://dor.alaska.gov/department-of-revenue/news-detail/2024/09/19/department-of-revenue-announces-2024-permanent-fund-dividend-amount-and-energy-relief)
with the 2024 dividend, using \$190.3 million from the general fund
([annual report for 2024](https://dor.alaska.gov/docs/permanentfunddividendlibraries/annual-reports/2024-pfd-annual-report.pdf?sfvrsn=214f2751_1#page=4),
page 4). So every energy relief payment that a recipient got in 2023 came from
the 2022 program, and the model leaves all of them out.

The model counts every payment from 2024 on. In
[section 2 of Notice 2023-56](https://www.irs.gov/pub/irs-drop/n-23-56.pdf#page=2),
the IRS says the news release applied only to payments that states made in
2022. In section 4.03, it adds only 2023 payments under 2022 programs. In
[Publication 525 for 2024](https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=32),
the IRS tells filers not to reduce Schedule 1 line 8g by the energy relief
portion and treats the entire \$1,702 as taxable. The model's \$1,403.83 of PFD
and \$298.17 of energy relief add up to that. The
[PFD Division](https://pfd.alaska.gov/payments/tax-information) says the \$1,200
dividend for 2026 includes the energy relief payment, and that dividends for
adults "are taxable for federal income tax purposes". The model's \$1,000 and
\$200 add up to that, so an Alaskan adult with \$50,000 of wages has federal AGI
of \$51,200 in 2026.

A payment counts wherever the recipient lives, though the model calculates
`ak_energy_relief` only for Alaska residents. When a dataset or user supplies
energy relief or a regular dividend for someone who has since moved, the amount
stays in federal gross income.

## Medicaid income in the receipt month

For a current-month Medicaid assessment, the model counts a lump-sum dividend
paid with taxable energy relief in the month of receipt. Supply
`medicaid_ak_pfd_income_month` as the month Medicaid assesses
(1 for January to 12 for December), not the receipt month. PolicyEngine compares
that assessed month against the scheduled October distribution for the combined
2024 and 2026 payments. Set `medicaid_ak_pfd_payment_timing` to `INCOME_MONTH`
or `OTHER_MONTH` when the actual timing is known. If the model has neither
reported timing nor a month it can infer, or timing is explicitly set to
`UNKNOWN`, the estimate uses both annual taxable amounts unless both actual
receipt amounts are supplied.

Alaska's [distribution schedule](https://pfd.alaska.gov/) includes prior-year
disbursements. If a combined payment differs from the current schedule
(including a delayed prior-year payment), or if the annual total includes
multiple payments, supply the actual assessed-month receipt amounts:

- `medicaid_ak_pfd_dividend_received`: the regular portion of any combined
  payments plus any separate regular dividends received that month.
- `medicaid_ak_pfd_energy_relief_received`: total taxable energy relief
  received that month, excluding any relief received in other months.

Enter zero for a component not received that month; the default of -1 for
either component means its amount is not reported. Explicit amounts take
precedence over the estimates for those components and cannot exceed the
respective annual taxable amounts. With known timing, estimate any unreported
relief as the full annual taxable relief in the combined payment's receipt
month and zero elsewhere. Estimate any unreported regular dividend in that
receipt month up to the current scheduled regular amount; when there is no
scheduled combined payment in the year or the actual receipt is in a different
known month, use the annual regular amount instead. With unknown timing,
provide both actual amounts to use a receipt-month calculation. Otherwise the
annual estimate retains both annual taxable amounts.

The assessment month, timing and reported receipt amounts apply only to the
year stated. They can be explicitly set for that year using the calculation
API even though their computed defaults keep them out of the API's input
metadata. Federal gross income and the Medicaid dependent filing test use the
full annual taxable amounts.

[42 CFR § 435.603(e)(1)](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-603.pdf#page=2)
counts a lump sum only in the month received. Section (h)(1) requires current
monthly household income for applicants and new enrollees, while
[(h)(2)](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-603.pdf#page=3)
permits a state to elect a different budget period for current beneficiaries.

Medicaid MAGI counts both taxable and nontaxable Social Security under
[26 U.S.C. § 36B(d)(2)(B)](https://www.govinfo.gov/content/pkg/USCODE-2024-title26/pdf/USCODE-2024-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec36B.pdf#page=4).
Known benefits stay with their recipient, and only the unallocated tax-unit
residual is shared among filers. A payment that changes the federal taxable
share of benefits leaves their attribution to each joint filer for Medicaid
unchanged. A non-filing child's known benefits remain in the child's own MAGI
but are excluded from household income under
[42 CFR § 435.603(d)(2)(i)](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-603.pdf#page=1).
