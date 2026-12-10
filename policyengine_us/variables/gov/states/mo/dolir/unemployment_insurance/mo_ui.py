from policyengine_us.model_api import *


class mo_ui(Variable):
    """Annual Missouri regular Unemployment Insurance benefit for one claim.

    Not modeled:
        Alternate and extended base periods, subsequent-claim reuse of wage
        credits, severance allocation across quarters, non-monetary eligibility
        (including less-than-full-time work in partial weeks), disqualifications,
        offsets (pensions, severance, workers' compensation), Extended Benefits,
        training extensions, work sharing, and interstate claim administration.
        The first eligible week is initially unpaid, then becomes compensable
        when the claim balance is at most that week's payment (§ 288.040.1(4)).
        The annual calculation includes the waiting week and omits the timing
        and exhaustion condition for that payment. It uses the same weekly
        earnings for all claimed weeks and treats the modeled year as one
        benefit year.

    Microsimulation limitation: The wage and quarter inputs default to zero
    and are not imputed in the national dataset, so the program is inert in
    dataset runs.
    """

    value_type = float
    entity = Person
    label = "Missouri unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "mo_ui_monetarily_eligible"
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.030",
        "https://revisor.mo.gov/main/OneSection.aspx?bid=47677&section=288.040",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.040",
        "https://revisor.mo.gov/main/OneSection.aspx?bid=33834&section=288.060",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mo.dolir.unemployment_insurance
        weekly_payable = person("mo_ui_weekly_payable", period)
        maximum_benefit_amount = person("mo_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # Partial payments can continue beyond 20 weeks within the benefit year.
        weeks_paid = clip(weeks_unemployed, 0, p.duration.max_claim_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
