from policyengine_us.model_api import *


class nj_ui(Variable):
    """Annual New Jersey regular Unemployment Insurance benefit under the
    Unemployment Compensation Law (N.J.S.A. 43:21-1 et seq.). It models
    monetary eligibility (§ 43:21-4(e)(4)), the weekly benefit rate and
    dependency allowance (§ 43:21-3(c)), partial benefits (§ 43:21-3(b) and
    § 43:21-19(m)) and the maximum total benefits (§ 43:21-3(d)).

    No waiting week: § 43:21-4(d) says "The waiting period provided by this
    subsection shall not apply to benefit years commencing on or after January
    1, 2002", so every week in weeks_unemployed is paid.

    weeks_unemployed counts claimed weeks of unemployment as
    § 43:21-19(m)(1)(A) defines them: weeks without full-time work whose
    remuneration, counted after the disregard, is less than the weekly benefit
    rate. N.J.A.C. 12:17-2.1 also limits a week of partial unemployment to one
    with no more than 80 percent of the hours normally worked in the
    claimant's occupation; count only such weeks. The formula does not test
    hours. nj_ui_gross_weekly_earnings describes one representative week,
    applied to every claimed week.

    Section 43:21-3(d)(2) bars benefits "in excess of 26 times his weekly
    benefit rate in any benefit year", a dollar total rather than a count of
    payments, so a partial claimant keeps drawing reduced payments past 26
    weeks until the maximum benefit amount is paid or the 364-day benefit year
    (§ 43:21-19(d), 52 weeks) ends. NJDOL's employer FAQ describes a limit of
    26 weeks of benefits (source-conflict candidate
    us-nj:ui-maximum-benefits-26-weeks), and its calculator page a 365-day
    benefit year (candidate us-nj:ui-benefit-year-364-days); the model follows
    the statute.

    One claim per year: each year's inputs describe one claim whose benefit
    year the simulated calendar year covers. No balance, prior payment or
    dependency determination carries across January 1, so a claim spanning two
    calendar years is computed in each year's run as if a new benefit year
    began, and year-by-year runs can pay more than one benefit year's maximum.

    Parameters are read on January 1 of the simulated year. NJDOL changes the
    maximum weekly benefit rate, base-week amount and alternative earnings
    amount only for claims beginning on or after January 1 (2026: $905, $310
    and $15,500; 2027: $937, $319 and $16,000). P.L.2026, c.47, approved and
    effective July 22, 2026, changed the § 43:21-19(m)(2) exclusion of county
    board of elections pay mid-year; no parameter carries that rule, which
    callers apply through nj_ui_gross_weekly_earnings (source-conflict
    candidate us-nj:ui-election-board-pay-limit).

    Not modeled: the alternative base years in § 43:21-19(c)(1) and the
    disability base years in § 43:21-19(c)(2)-(3); agricultural-crop
    eligibility (§ 43:21-4(e)(5)); successive-benefit-year requalification
    (§ 43:21-4(e)(6)); non-monetary eligibility (able, available and actively
    seeking work), disqualifications and the corporate-officer exclusion;
    self-employment assistance allowances; pension, severance and workers'
    compensation offsets; the § 43:21-3(d)(2) limit of one and one-half times
    the maximum for a claimant who qualifies under both § 43:21-4(c) and (f)
    in one benefit year; varying earnings by claimed week; Extended Benefits,
    training extensions and work sharing; and interstate and combined-wage
    claims (the household's state stands in for the state paying the claim).
    New Jersey sets no minimum weekly benefit, so none is imposed.

    Microsim limitation: the wage, base-week, dependent and earnings inputs
    default to 0 and are not imputed in the national dataset, so the program
    is inert in dataset runs and pays benefits only when those inputs are
    supplied.
    """

    value_type = float
    entity = Person
    label = "New Jersey Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "nj_ui_monetarily_eligible"
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41225?f=templates$fn=document-frameset.htm",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41232?f=templates$fn=document-frameset.htm",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/index.shtml",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance
        weekly_payable = person("nj_ui_weekly_payable", period)
        maximum_benefit_amount = person("nj_ui_maximum_benefit_amount", period)
        # § 43:21-4(d): no waiting week for benefit years from January 1, 2002.
        # § 43:21-19(d): the 364-day benefit year holds at most 52 weeks.
        # Candidate: us-nj:ui-benefit-year-364-days
        weeks = min_(
            max_(person("weeks_unemployed", period), 0),
            p.duration.benefit_year_weeks,
        )
        # § 43:21-3(d)(2) limits the dollar total, not the count of weeks.
        # § 43:21-6(b)(1) lets the division reduce a determination "to avoid
        # payment of benefits for a number of weeks in excess of the maximum
        # specified in subsection (d) of R.S.43:21-3", which points back to
        # that dollar limit and adds no separate week count.
        # Candidate: us-nj:ui-maximum-benefits-26-weeks
        return min_(weekly_payable * weeks, maximum_benefit_amount)
