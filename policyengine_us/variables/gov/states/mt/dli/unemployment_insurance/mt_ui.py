from policyengine_us.model_api import *


class mt_ui(Variable):
    """Annual Montana Unemployment Insurance benefit. Implements the
    qualifying-wage tests (MCA 39-51-2105), the weekly benefit amount and its
    minimum and maximum (39-51-2201), the maximum benefit amount from the
    base-period-to-high-quarter ratio table (39-51-2204), the one-week unpaid
    waiting period (39-51-2104(1)(c)), and partial payments with the
    two-times-WBA earnings limit (39-51-2202, 39-51-2101(1)(b)(ii)).

    Paid weeks are not capped at the table's number of weeks: 39-51-2204
    entitles a claimant "to a total amount of benefits equal to" the weekly
    benefit amount times the weeks in the table, and DLI says partial
    benefits work "like a checking account", so a partial claimant keeps
    drawing reduced payments until the maximum benefit amount is used up.

    One claim per year. Each set of inputs describes one claim whose benefit
    year the simulated calendar year covers, starting from the full maximum
    benefit amount with a fresh waiting week (DLI: "There is only one Waiting
    Week per Benefit Year"). A balance, prior payments or a served waiting
    week carried across January 1 is not modeled, so a claim that began the
    previous year can be paid one week too little here if its waiting week
    was already served, or overpaid by the amount already drawn when the
    maximum benefit amount binds.

    Weeks and earnings. weeks_unemployed counts weeks of unemployment as
    39-51-2101 defines them, including the waiting week: weeks with no work
    and no wages, and weeks of reduced hours for lack of work with wages
    below twice the weekly benefit amount. The caller applies the hours
    condition and the 40-hour rule (39-51-2101(1)(b)(i) and (2)), since
    PolicyEngine has no weekly-hours input. mt_ui_gross_weekly_earnings holds
    the countable earnings of one representative claimed week and applies to
    every paid week; with uneven earnings an average can misstate the total.
    At a $400 weekly benefit amount, two paid weeks with $0 and $300 of
    earnings pay $700, while $150 in each pays $750. See
    mt_ui_gross_weekly_earnings for which pay counts and in which week.

    Wages. The wage inputs describe the claim's applicable base period: the
    standard base period or, when its wages do not qualify, the alternate base
    period of the 4 most recently completed quarters (39-51-201(2)(a) and (b)).
    The caller supplies the applicable period; the model does not choose. Base
    period wages are wages paid, as 39-51-2105 requires. Under ARM
    24.40.809(3), "If a claimant's wage records have not been received, and the
    claimant was employed by an insured employer", DLI may consider unpaid
    wages if the claimant completes "a signed, dated, and notarized affidavit"
    and provides at least one of the listed supporting documents; the model
    does not. In a 2026 run, $4,000 paid over three quarters ($2,000, $1,000
    and $1,000) plus $500 documented as unpaid in a fourth qualifies for
    nothing here; counting the unpaid wages under the model's other rules gives
    $4,104 (18 weeks at $228). PolicyEngine stores wages as float32, which
    cannot always distinguish adjacent cents above $131,072. The model reads
    each stored wage once, as its nearest whole cent, so above that amount an
    entered cent can be read as a neighbouring cent and a result on a
    duration-table line or a wage floor can move either way; an amount with a
    fraction of a cent is read at its nearest cent. _exact.py gives the bounds.

    Residence stands in for Montana employment. The model computes Montana UI
    only for people in Montana households. Section 39-51-203 primarily looks to
    whether service is localized in Montana and uses a worker's residence only
    in specified cases of service not localized in any state and of service
    outside the state under an approved employer election. The model always
    uses residence as a proxy. An otherwise eligible claimant who moves out of
    Montana after covered Montana work gets nothing here although Montana would
    pay an interstate claim, and a Montana resident whose wages were earned in
    another state gets Montana's formula here.

    July timing. The minimum and maximum weekly benefit amounts and the
    average annual wage change each July 1 for benefit years commencing on or
    after that date. Each parameter is dated at its true July 1 effective
    date, and a YEAR run reads the values in force on January 1, so a July
    change applies from the next calendar year. In 2026 the first benefit
    year under the new values begins Sunday, July 5. For claims beginning
    July 5 through December 27, 2026, a 2026 run uses the July 2025 values
    ($228 minimum, $767 maximum, $59,106.64 average annual wage) instead of
    the July 2026 values ($239, $804, $61,987.12). It understates the weekly
    minimum by $11 and the maximum by $37, up to $264 and $888 over 24 full
    weeks; it pays some claims that the July 2026 floors would deny, with
    base period wages from about $4,137.47 to $4,339.09 (ratio test) or
    $29,553.32 to $30,993.55 (50% test); and at the minimum it pays nothing
    for a week with earnings of $456 to $477.99, which the $239 minimum's
    higher earnings limit would pay. A 2027 run applies the July 2026 values.

    Source choices that change payments (register entries in
    source_conflicts/candidates.yaml):
    - The weekly benefit amount takes the greater of the 1% and 1.9%
      computations, as DLI's estimator and its 2022 presentation to the
      Legislative Audit Committee do; the statute names both without
      choosing. In the register's example the greater pays $399 a week and
      the lesser $300, $1,980 apart over 20 full weeks.
    - Qualifying wages are compared with the exact 7% and 50% floors. DLI's
      estimator rounds the floors to the nearest dollar, which can change the
      whole award for base period wages within 50 cents of a floor.
    - The weekly benefit amount is rounded down to a whole dollar, as
      39-51-2201(1) says. DLI's estimator rounds the 1% computation to the
      nearest dollar, which can raise the weekly amount by $1.
    - Partial payments keep half dollars, since 39-51-2202 rounds only the
      wages and the one-fourth disregard. DLI's partial benefit calculator
      rounds the payment to the nearest dollar, a difference of up to 50
      cents a week.
    - The minimum and maximum are the lowest whole dollar at or above 20% and
      the highest whole dollar at or below 67.5% of the average weekly wage
      ($228 and $767 from July 2025; $239 and $804 from July 2026), so a
      weekly benefit amount stays within the statutory bounds. DLI's benefits
      estimator uses $227, $238 and $805, rounded to the nearest dollar.
    - Base period wages count only wages paid (see Wages above).

    Not modeled: automatic choice between the standard and alternate base
    periods; the base period for temporary total disability
    (39-51-201(2)(d)); interstate (liable-state) and combined-wage claims
    (39-51-201(2)(c)); emergency waivers, such as DLI's March 2020 waiver of
    the waiting week; non-monetary eligibility (able, available and seeking
    work under 39-51-2104) and all disqualifications; the one-fifth weekly
    reduction per day unavailable (39-51-2104(2)); the requalifying earnings
    for a second benefit year (39-51-2107); the reduction for pensions and
    other income (39-51-2203) and other offsets such as severance and
    workers' compensation; railroad wages (39-51-2106) and the special rules
    for particular groups (39-51-2108 to 39-51-2116); Extended Benefits,
    additional training benefits and work sharing.

    Microsim limitation: the wage inputs feeding this program (base period
    and quarterly wages, weekly earnings) default to 0 and are not imputed in
    the national dataset, so the program is inert in dataset runs and
    produces nonzero benefits only when those inputs are supplied through the
    household calculator.
    """

    value_type = float
    entity = Person
    label = "Montana Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "mt_ui_monetarily_eligible"
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0040/0390-0510-0220-0040.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0040/0390-0510-0210-0040.html",
        "https://uid.dli.mt.gov/claimants/partial-benefit-calculator",
        # PDF pages 7, 16
        "https://uid.dli.mt.gov/_docs/claims-processing/claimant-handbook.pdf#page=7",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0010/0390-0510-0220-0010.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0020/section_0030/0390-0510-0020-0030.html",
        "https://news.dli.mt.gov/News/2020/03/241",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.dli.unemployment_insurance
        weekly_payable = person("mt_ui_weekly_payable", period)
        maximum_benefit_amount = person("mt_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # MCA 39-51-2104(1)(c): the first week of total unemployment is an
        # unpaid waiting week.
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
