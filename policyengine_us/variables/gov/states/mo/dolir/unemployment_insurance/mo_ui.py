from policyengine_us.model_api import *


class mo_ui(Variable):
    """Annual Missouri regular Unemployment Insurance benefit for one claim.

    The first claimed week is the waiting week. It becomes compensable once
    the remaining claim balance is at most that week's payment
    (§ 288.040.1(4)), so the annual amount pays it only when the claimed
    weeks reach the maximum benefit amount.

    Not modeled:
        Alternate and extended base periods, subsequent-claim reuse of wage
        credits, severance allocation across quarters, non-monetary eligibility
        (including less-than-full-time work in partial weeks), disqualifications,
        offsets (pensions, severance, workers' compensation), Extended Benefits,
        training extensions, work sharing, and interstate claim administration.
        The calculation uses the same weekly earnings for all claimed weeks and
        treats the modeled year as one benefit year.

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
        weeks_claimed = clip(weeks_unemployed, 0, p.duration.max_claim_weeks)
        # The waiting week becomes compensable once the remaining balance is at
        # most one week's payment, which happens only when the claimed weeks
        # reach the maximum benefit amount.
        exhausts = weekly_payable * weeks_claimed >= maximum_benefit_amount
        paid_weeks = max_(weeks_claimed - p.duration.waiting_weeks, 0)
        return where(exhausts, maximum_benefit_amount, weekly_payable * paid_weeks)
