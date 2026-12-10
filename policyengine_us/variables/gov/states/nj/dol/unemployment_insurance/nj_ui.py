from policyengine_us.model_api import *


class nj_ui(Variable):
    """Annual New Jersey regular Unemployment Insurance benefit under
    N.J.S.A. 43:21-1 et seq. It models monetary eligibility (§ 43:21-4(e)(4)),
    the weekly rate and dependency allowance (§ 43:21-3(c)), partial benefits
    (§ 43:21-3(b)), and the maximum dollar total (§ 43:21-3(d)). Section
    43:21-4(d) says the waiting period does not apply from 2002, so no claimed
    week is deducted. Section 43:21-3(d)(2) limits benefits to "26 times his
    weekly benefit rate," a dollar total rather than a count of payments; a
    partial claimant can therefore claim more than 26 reduced-payment weeks.

    One claim per year: inputs describe one claim whose 364-day benefit year
    (§ 43:21-19(d)) the simulated year covers. No balance carries across
    January 1, so a cross-year claim is treated as a new claim in each run.
    Parameters are read on January 1; the published annual amounts change only
    on January 1 (2026: $905 maximum, $310 base week, $15,500 alternative
    earnings; 2027: $937, $319 and $16,000).

    Not modeled: alternative and extended base periods; agricultural-crop
    eligibility; successive-benefit-year requalification; non-monetary
    eligibility and the 80%-of-normal-hours partial-work condition;
    disqualifications; pension, severance and workers' compensation offsets;
    varying earnings by claimed week; benefit-year carryover; Extended
    Benefits, training extensions and work sharing; election-board pay; and
    interstate or combined-wage claims. No sourced statutory minimum weekly
    benefit was available, so none is imposed. The wage and base-week inputs
    default to zero and are not imputed, making this program inert in dataset
    runs unless claim data are supplied.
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
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/index.shtml",
    )

    def formula(person, period, parameters):
        weekly = person("nj_ui_weekly_payable", period)
        # § 43:21-19(d)'s 364 days contain at most 52 claimed weeks.
        weeks = min_(max_(person("weeks_unemployed", period), 0), 52)
        maximum = person("nj_ui_maximum_benefit_amount", period)
        return min_(weekly * weeks, maximum)
