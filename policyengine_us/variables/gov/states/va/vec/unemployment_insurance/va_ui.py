from policyengine_us.model_api import *


class va_ui(Variable):
    """Annual Virginia regular Unemployment Insurance benefit for one claim.

    Not modeled: alternate and extended base periods; non-monetary
    eligibility, disqualifications, and second-benefit-year requalification;
    offsets for pensions, severance, and workers' compensation; Extended
    Benefits, training extensions, and work sharing; the waiting-week waiver
    for employer closure or bankruptcy with unpaid final wages; separate
    weekly wage amounts and allocation across week boundaries; and carrying
    a claim across calendar years.

    Microsimulation limitation: the wage inputs default to zero and are
    not imputed in the national dataset, so the program is inert in dataset
    runs. The claim effective month defaults to January.
    """

    value_type = float
    entity = Person
    label = "Virginia unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "va_ui_monetarily_eligible"
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-602/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-603/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-607/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-612/",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.va.vec.unemployment_insurance
        weekly_payable = person("va_ui_weekly_payable", period)
        maximum_benefit = person("va_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # Section 607 caps the benefit year in dollars, so reduced partial
        # payments can run past the maximum weeks until that amount is paid.
        weeks_paid = max_(weeks_unemployed - p.duration.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit)
