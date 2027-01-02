from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages


class nv_ui_maximum_benefit_amount(Variable):
    documentation = """
    Nevada UI maximum benefit amount for the benefit year: the lesser of 26
    times the weekly benefit amount or one-third of base period wages,
    computed to the next lower multiple of $1 (NRS 612.355(1)).

    Zero unless nv_ui_monetarily_eligible is true. For a claimant who fails
    only the test for a later benefit year, the zero is how the model works,
    not a sign that the state set no amount (see nv_ui).
    """

    value_type = float
    entity = Person
    label = "Nevada UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nv_ui_monetarily_eligible"
    reference = (
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec355",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.detr.unemployment_insurance.mba
        weekly_benefit_amount = person("nv_ui_weekly_benefit_amount", period)
        base_period_wages = max_(
            claim_wages(person)("nv_ui_base_period_wages", period), 0
        )
        weekly_benefit_cap = weekly_benefit_amount * p.max_weeks
        base_period_wages_cap = base_period_wages / p.base_period_wages_divisor
        return np.floor(min_(weekly_benefit_cap, base_period_wages_cap))
