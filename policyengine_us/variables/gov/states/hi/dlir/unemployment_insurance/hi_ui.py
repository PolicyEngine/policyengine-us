from policyengine_us.model_api import *


class hi_ui(Variable):
    """Annual Hawaii Unemployment Insurance benefit. Implements the monetary
    eligibility tests (HRS § 383-29(a)(5) and HAR § 12-5-1), the weekly
    benefit amount (HRS § 383-22(b)), the partial benefit reduction (HRS
    § 383-23 and the § 383-1 definition of unemployment), the maximum benefit
    amount (HRS § 383-24), and the unpaid waiting week (HRS § 383-29(a)(4)).

    HRS § 383-24 caps "maximum potential benefits ... in a benefit year" at
    twenty-six times the weekly benefit amount. It limits dollars, not weeks,
    so a partial claimant keeps drawing reduced payments past 26 weeks until
    that amount is used up.

    Not modeled: the HRS § 383-1 alternative base period and the § 383-29(a)(5)
    redetermination on it; the § 383-29(a)(5) requalification requirement of
    wages of five times the new weekly benefit amount after a prior benefit
    year; the § 383-29.6 conditions for a partial claim (attachment to a
    regular employer, full-time worker, lack of full-time work); the
    § 383-22(b) annual derivation of the maximum weekly benefit amount from
    the state average weekly wage (only the published dollar amount is
    parameterized) and its application by benefit-year start date rather than
    calendar year; non-monetary eligibility under § 383-29(a)(1)-(3) and (6)
    and § 383-29(b); disqualifications under § 383-30; offsets for pensions,
    separation pay, workers' compensation and temporary disability benefits;
    Extended Benefits, training extensions and work sharing; and combined
    wages from other states.

    Microsimulation limitation: the wage inputs (high-quarter and base-period
    wages, quarters with wages, and weekly earnings) default to 0 and are not
    imputed in the national dataset, so the program is inert in dataset runs
    and produces nonzero benefits only when those inputs are supplied through
    the household calculator.
    """

    value_type = float
    entity = Person
    label = "Hawaii unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "hi_ui_monetarily_eligible"
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0024.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dlir.unemployment_insurance
        weekly_payable = person("hi_ui_weekly_payable", period)
        maximum_benefit_amount = person("hi_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # HRS § 383-29(a)(4): one week of unemployment in the benefit year is
        # an unpaid waiting period.
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        # The same weekly earnings are assumed in every week claimed.
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
