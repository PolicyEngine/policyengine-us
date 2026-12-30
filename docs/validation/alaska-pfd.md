# Alaska Permanent Fund Dividend in model comparisons

PolicyEngine automatically calculates `ak_permanent_fund_dividend` and
`ak_energy_relief` for each person who lives in Alaska, holds one of the
immigration statuses in the dividend statute, and takes up the dividend. These
amounts are calculated benefits. Beginning with the 2026 dividend, the model
also checks supplied qualifying-year residence and immigration status. Annual
inputs cannot establish residence throughout that year or on the application
date. The model also lacks inputs for filing an application, 72 consecutive
hours of presence in the prior two years, allowable absences, Selective Service
compliance, and a felony sentence or conviction-based incarceration during
that year. `is_incarcerated` records no
conviction and does not tie to that year, so it does not affect the dividend.
Supplying wages and other known income does not disable either calculation.

The regular PFD is included in federal gross income for nondependent people.
A dependent child's PFD is not automatically added to the parent's adjusted
gross income (AGI). Tax-unit membership alone does not determine dependent
status; supply explicit roles or dependent status when constructing a household.
The regular dividend appears on [2022 Schedule 1, line
8g](https://www.irs.gov/pub/irs-prior/f1040s1--2022.pdf#page=1).

## Who files the return

For an annual 2026 calculation, enter `tax_unit_role_input` for **every**
member and specify joint filing for spouses. Ages 18 and 17 could also
describe siblings. With no wages, the couple reports 2 × \$1,200 = \$2,400.

```yaml
people:
  head: {age: 18, tax_unit_role_input: HEAD, employment_income: 0}
  spouse: {age: 17, tax_unit_role_input: SPOUSE, employment_income: 0}
tax_units:
  joint: {members: [head, spouse], filing_status: JOINT}
households:
  home: {members: [head, spouse], state_code: AK}
```

The same issue arises at 17 and 16. With \$38,000 in wages, the spouses
report \$40,400 of joint AGI and neither has dependent income.

```yaml
people:
  head: {age: 17, tax_unit_role_input: HEAD, employment_income: 19000}
  spouse: {age: 16, tax_unit_role_input: SPOUSE, employment_income: 19000}
tax_units:
  joint: {members: [head, spouse], filing_status: JOINT}
households:
  home: {members: [head, spouse], state_code: AK}
```

For a supported unmarried partner who qualifies as a dependent, enter
`HEAD` and `DEPENDENT` and omit joint filing. Without complete roles the
usual defaults apply. Age alone cannot establish marriage.

### An adult child's separate return

A nondisabled 25-year-old is past the qualifying child age in IRC 152(c)(3).
In 2026, \$4,200 of wages plus \$1,000 and \$200 gives \$5,400, above the
\$5,300 qualifying relative limit in IRC 152(d)(1)(B) and
[Rev. Proc. 2025-32](https://www.irs.gov/pub/irs-drop/rp-25-32.pdf).
With support and relationship established, \$4,099.99 of pay passes that
income test. At \$4,100 or more it fails. This limit does not apply to a
qualifying child.

```yaml
people:
  parent: {age: 50, employment_income: 73000, tax_unit_role_input: HEAD}
  spouse: {age: 50, tax_unit_role_input: SPOUSE}
  adult:
    age: 25
    employment_income: 4200
    is_permanently_and_totally_disabled: false
    tax_unit_role_input: HEAD
tax_units:
  parents: {members: [parent, spouse], filing_status: JOINT}
  own: {members: [adult], filing_status: SINGLE}
households:
  home: {members: [parent, spouse, adult], state_code: AK}
```

The parents report \$75,400. The adult's \$16,100 single standard deduction
leaves no taxable income. Entering the adult as a dependent instead would
limit the deduction under IRC 63(c)(5) to \$4,200 + \$450 = \$4,650,
leaving \$750 taxable at 10% and \$75 of tax. It would also raise the parents'
premium tax credit income from \$75,400 to \$80,800. Setting only
`is_tax_unit_dependent: false` in their unit puts the adult's income on
their return. Supply the separate unit to keep the income on its own return.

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
indefinite parole, and conditional permanent residents. Use `NONIMMIGRANT` for
valid nonimmigrant status and set `ak_nonimmigrant_status_allows_us_domicile`
to true if the status permits U.S. domicile. Use `LEGAL_PERMANENT_RESIDENT`
for indefinite parole and conditional permanent residence. Under 15 AAC
23.154(b) and (d), a person whose status requires a foreign residence fails,
and a limited-stay nonimmigrant fails the residence test until they take a
significant step toward a permanent or indefinite status. Use the take-up input
for that separate residence test. On its [immigration
page](https://pfd.alaska.gov/eligibility/immigration), the department's
Permanent Fund Dividend Division also describes paths for US nationals and
Compact of Free Association migrants. The dividend formula currently uses
`LEGAL_PERMANENT_RESIDENT` as a proxy when the Division accepts someone
under one of those paths.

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
For dividends before 2026, PolicyEngine reads the dividend-year status.
From the 2026 dividend on, the model reads the year before the dividend, the qualifying year.
Supply that year's `state_code_str`, `state_code`, `state_name`, or `state_fips` for
each household and `immigration_status` or `immigration_status_str` for each
person. If a row omits a history input, its dividend-year check applies.
Enter the state of residence for that year. Washington residence in 2025
means no 2026 payment, even for someone who now lives in Alaska. An Alaskan
away only for an allowable absence under AS 43.23.008, such as military
service or full-time study, enters Alaska for 2025. An otherwise eligible
applicant then receives \$1,000 plus \$200, or \$1,200 instead of \$0.
Annual immigration status cannot establish the exact grant date. Use the take-up input when the grant date makes
the applicant ineligible.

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
that dividend. Beginning in 2026, supply `birth_year` to apply the cutoff.
For a 2026 dividend, a birth year of 2026 denies both payments.

Supply `parent_1_id` or `parent_2_id` and matching `person_id` values to link a
child to parents in the household. Count each distinct nonzero ID once.
For a child born in the qualifying year, no ID or an ID that matches nobody
in the home leaves the child's own result unchanged. This includes a parent
living elsewhere, even if that parent appears in another household in the
same calculation. With two linked parents, one must qualify. One linked
parent who fails the tests leaves open the possibility that another
independently eligible adult in the home is the missing parent.

For a qualifying-year birth, an eligible parent under 18 can also establish
the link. Subtract children already linked to that parent from
`own_children_in_household`. The remaining count must cover every other
child under 18 in the home, excluding the parent and those linked children.
Even a child with two parent IDs counts because one ID can name a
stepparent. If two children could fill one place, the model cannot choose.
Without a count, the teenager could be an uncle. The count cannot establish
who adopted a child.
Supply the missing parent ID to resolve ambiguity or identify a parent in
another home. A nonresident parent's eligibility remains unknown.

### Foreign-born adoptees

Enter `adopted_this_year` as true for the year of adoption. The immigration
timing exception has no two-year limit. The model checks the dividend year
and the preceding 18 years, regardless of current age. It applies the same
parent rules as for a qualifying-year birth. When the exception applies,
the prior year's status cannot disqualify the adoptee, who must still have
an eligible status in the dividend year. [15 AAC 23.154(f), printed p. 56](https://pfd.alaska.gov/docs/permanentfunddividendlibraries/statutes-and-regulations/2023-statutes-and-regulations.pdf?sfvrsn=70043cac_1#page=62)

### Birth years in survey data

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
the year, would put all of them in the dividend year. The model uses only a
birth year supplied as an input for the cutoff. If birth year or parent links
are unavailable, set take-up to false for a child who fails the corresponding
requirement.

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

For a known nonapplicant, use this person input in a 2026 calculation:

```yaml
age: 40
employment_income: 47000
takes_up_ak_permanent_fund_dividend_if_eligible: false
```

Both payments are zero and gross income is \$47,000. A blank answer could
also describe an applicant, so it defaults to true. With the same wages
that gives \$48,200 in 2026 or \$48,702 in 2024. A zero regular dividend
alone still leaves \$200 or \$298.17 of relief, respectively.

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
income under [IRC § 61](https://uscode.house.gov/us/usc/t26/s61/), subject to
`gov.irs.gross_income.ak_energy_relief_excluded` by year. When a reform lists
`ak_energy_relief` directly, the taxable component returns zero in either
order. In 2026, counting both names would add a second \$200 to \$26,539 of
wages, \$1,000 of regular PFD and \$200 of relief. Gross income and ACA MAGI
are \$27,739, and Medicaid MAGI is \$27,539.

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

## Energy relief in Medicaid and CHIP income

Medicaid and CHIP count taxable relief in one month. [42 CFR §
435.603(e)(1)](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-603.pdf#page=2)
says: "An amount received as a lump sum is counted as income only in the month
received." Alaska calls the 2024 relief a one-time payment and paid it in
October, so it doesn't count in the other eleven months. The model cannot
identify the assessment month. Choose one month for the situation and set
`ak_energy_relief_received_in_medicaid_assessment_month` to true for each person
paid that month. False or omitted means no receipt that month. The flag
defaults to false each year. Medicaid MAGI continues to exclude the lump sum.
Household income then stands for the marked month at a yearly rate, and what
depends on it follows for the whole year: Medicaid and CHIP, the premium tax
credit, WIC and net income. For a year's total, add one twelfth of the result
with the flag and eleven twelfths of the result without it.

For example, an Alaskan adult with \$24,400 of wages in 2024 has \$26,102 of
federal gross income: the wages, a \$1,403.83 dividend and \$298.17 of relief.
Their Medicaid income is \$25,803.83, under the \$25,968 limit, so they qualify.
If they applied in October, when the payment arrived, that month's whole payment
would count. Their annualized income would be \$25,803.83 + 12 × \$298.17 =
\$29,381.87, over the limit. This annual rate represents one extra \$298.17
in October. Divide each month's rate by twelve before adding the months.

The regular dividend recurs every year, and the model still counts one twelfth
of it each month. That follows Alaska's own practice: in Medicaid hearing
decisions from 2017 to 2022 (OAH 17-0517-MDE, 17-0907-MDE, 18-0781-MDE and
22-0286-MDE), the year's dividend counts as one twelfth in each month assessed.
Those decisions don't cover a one-time relief payment.

A federal reform can count the relief under either name,
`taxable_ak_energy_relief` or `ak_energy_relief`. The receipt month includes
the payment once even with both names, and nothing with neither.

The relief still counts in federal amounts that Medicaid and the premium tax
credit use:

- A dependent's gross income decides whether they must file a federal return, and
  so whether their income counts for the household.
- Federal income limits can reduce a deduction, such as the one for student loan
  interest. Medicaid income uses the deduction the person gets, so it can be
  slightly higher.
- The premium tax credit uses the year's modified AGI (`aca_magi`). It starts from
  `medicaid_magi`, calculated or supplied, and adds back the relief of the filers
  and of each dependent in the tax family who must file. A supplied
  `medicaid_magi` should therefore leave the relief out. When a dependent is
  outside the tax family, the model rebuilds the total without them, so a
  supplied `medicaid_magi` doesn't carry over: supply `aca_magi` itself.
